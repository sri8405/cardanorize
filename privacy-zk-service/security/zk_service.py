import os
import json
import subprocess
import tempfile
import logging
from pathlib import Path
from typing import Dict, Optional, Tuple
from fastapi import HTTPException

logger = logging.getLogger(__name__)

# Paths
CIRCUIT_DIR = Path(__file__).parent.parent.parent / "circuits"
CIRCUIT_FILE = Path(__file__).parent.parent.parent / "budget.circom"
CIRCOMLIB_PATH = os.getenv("CIRCOMLIB_PATH", "node_modules/circomlib")

class ZKService:
    """Service for generating and verifying zero-knowledge proofs using Circom circuits."""
    
    def __init__(self):
        self.circuit_dir = CIRCUIT_DIR
        self.circuit_file = CIRCUIT_FILE
        self.circuit_dir.mkdir(exist_ok=True)
        
        # If circuit file doesn't exist in expected location, check alternatives
        if not self.circuit_file.exists():
            # Check if it's in the circuits directory
            alt_path = self.circuit_dir / "budget.circom"
            if alt_path.exists():
                self.circuit_file = alt_path
            else:
                logger.warning(f"Circuit file not found at {self.circuit_file} or {alt_path}")
        
    def _check_dependencies(self) -> bool:
        """Check if required tools (circom, snarkjs) are available."""
        try:
            subprocess.run(["circom", "--version"], capture_output=True, check=True)
            subprocess.run(["snarkjs", "--version"], capture_output=True, check=True)
            return True
        except (subprocess.CalledProcessError, FileNotFoundError):
            return False
    
    def _compile_circuit(self, circuit_path: Path, output_dir: Path) -> Tuple[Path, Path]:
        """
        Compile a Circom circuit to R1CS and WASM.
        Returns (r1cs_path, wasm_path).
        """
        r1cs_path = output_dir / "circuit.r1cs"
        wasm_path = output_dir / "circuit.wasm"
        
        # Compile circuit - circom creates a directory with circuit name
        cmd = [
            "circom",
            str(circuit_path),
            "--r1cs",
            "--wasm",
            "--sym",
            "-o", str(output_dir)
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise HTTPException(
                status_code=500,
                detail=f"Circuit compilation failed: {result.stderr}"
            )
        
        # Circom creates files in a subdirectory named after the circuit file (without extension)
        circuit_name = circuit_path.stem  # "budget" from "budget.circom"
        circuit_output_dir = output_dir / circuit_name
        
        # Look for compiled files in the output directory
        possible_r1cs = [
            output_dir / f"{circuit_name}.r1cs",
            circuit_output_dir / f"{circuit_name}.r1cs",
            output_dir / "circuit.r1cs"
        ]
        
        possible_wasm = [
            output_dir / f"{circuit_name}.wasm",
            circuit_output_dir / f"{circuit_name}.wasm",
            output_dir / "circuit.wasm"
        ]
        
        # Find and copy R1CS file
        for possible in possible_r1cs:
            if possible.exists():
                if possible != r1cs_path:
                    import shutil
                    shutil.copy(possible, r1cs_path)
                break
        
        # Find and copy WASM file
        for possible in possible_wasm:
            if possible.exists():
                if possible != wasm_path:
                    import shutil
                    shutil.copy(possible, wasm_path)
                break
        
        # Also check for circuit_js directory (needed for witness generation)
        circuit_js_dir = circuit_output_dir / f"{circuit_name}_js"
        if circuit_js_dir.exists() and not (output_dir / "circuit_js").exists():
            import shutil
            shutil.copytree(circuit_js_dir, output_dir / "circuit_js")
        
        if not r1cs_path.exists():
            raise HTTPException(
                status_code=500,
                detail=f"R1CS file not found after compilation. Checked: {possible_r1cs}"
            )
        
        if not wasm_path.exists():
            raise HTTPException(
                status_code=500,
                detail=f"WASM file not found after compilation. Checked: {possible_wasm}"
            )
        
        return r1cs_path, wasm_path
    
    def _setup_circuit(self, r1cs_path: Path, output_dir: Path) -> Tuple[Path, Path]:
        """
        Generate trusted setup (powers of tau and zkey).
        Returns (ptau_path, zkey_path).
        """
        ptau_path = output_dir / "powersOfTau.ptau"
        zkey_path = output_dir / "circuit.zkey"
        
        # Check if ptau already exists
        if not ptau_path.exists():
            # Generate powers of tau (for testing, use a small ceremony)
            cmd = ["snarkjs", "powersoftau", "new", "bn128", "12", str(ptau_path), "-v"]
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode != 0:
                raise HTTPException(
                    status_code=500,
                    detail=f"Powers of tau generation failed: {result.stderr}"
                )
            
            # Contribute to ceremony
            cmd = ["snarkjs", "powersoftau", "contribute", str(ptau_path), str(ptau_path), "-v"]
            result = subprocess.run(cmd, capture_output=True, text=True, input="test contribution\n")
            if result.returncode != 0:
                raise HTTPException(
                    status_code=500,
                    detail=f"Powers of tau contribution failed: {result.stderr}"
                )
            
            # Prepare phase 2
            cmd = ["snarkjs", "powersoftau", "prepare", "phase2", str(ptau_path), str(ptau_path), "-v"]
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode != 0:
                raise HTTPException(
                    status_code=500,
                    detail=f"Phase 2 preparation failed: {result.stderr}"
                )
        
        # Generate zkey
        if not zkey_path.exists():
            cmd = [
                "snarkjs", "groth16", "setup",
                str(r1cs_path),
                str(ptau_path),
                str(zkey_path)
            ]
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode != 0:
                raise HTTPException(
                    status_code=500,
                    detail=f"Zkey generation failed: {result.stderr}"
                )
        
        return ptau_path, zkey_path
    
    def generate_proof(
        self,
        actual_spend: int,
        budget_limit: int,
        campaign_hash: str
    ) -> Dict:
        """
        Generate a zero-knowledge proof for budget check.
        
        Args:
            actual_spend: Private input - actual spending amount
            budget_limit: Public input - budget limit
            campaign_hash: Public input - campaign hash
        
        Returns:
            Dictionary containing proof and public inputs
        """
        if not self._check_dependencies():
            raise HTTPException(
                status_code=503,
                detail="ZK dependencies (circom, snarkjs) not available. Please install them."
            )
        
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            
            # Copy circuit file to temp directory
            circuit_path = tmp_path / "budget.circom"
            if not self.circuit_file.exists():
                raise HTTPException(
                    status_code=500,
                    detail=f"Circuit file not found: {self.circuit_file}"
                )
            
            # Read and modify circuit if needed (add circomlib path)
            circuit_content = self.circuit_file.read_text()
            circuit_path.write_text(circuit_content)
            
            # Compile circuit
            r1cs_path, wasm_path = self._compile_circuit(circuit_path, tmp_path)
            
            # Setup circuit
            ptau_path, zkey_path = self._setup_circuit(r1cs_path, tmp_path)
            
            # Prepare input JSON
            input_data = {
                "actualSpend": str(actual_spend),
                "budgetLimit": str(budget_limit),
                "campaignHash": str(campaign_hash)
            }
            input_path = tmp_path / "input.json"
            input_path.write_text(json.dumps(input_data))
            
            # Generate witness
            witness_path = tmp_path / "witness.wtns"
            
            # Try using snarkjs first (more reliable)
            cmd = [
                "snarkjs", "wtns", "calculate",
                str(wasm_path),
                str(input_path),
                str(witness_path)
            ]
            
            # Alternative: use node script if snarkjs fails
            circuit_js_dir = tmp_path / "circuit_js"
            generate_witness_js = circuit_js_dir / "generate_witness.js"
            if not Path(cmd[0]).exists() and generate_witness_js.exists():
                cmd = [
                    "node",
                    str(generate_witness_js),
                    str(wasm_path),
                    str(input_path),
                    str(witness_path)
                ]
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode != 0:
                raise HTTPException(
                    status_code=500,
                    detail=f"Witness generation failed: {result.stderr}"
                )
            
            # Generate proof
            proof_path = tmp_path / "proof.json"
            public_path = tmp_path / "public.json"
            cmd = [
                "snarkjs", "groth16", "prove",
                str(zkey_path),
                str(witness_path),
                str(proof_path),
                str(public_path)
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode != 0:
                raise HTTPException(
                    status_code=500,
                    detail=f"Proof generation failed: {result.stderr}"
                )
            
            # Read proof and public inputs
            proof_data = json.loads(proof_path.read_text())
            public_data = json.loads(public_path.read_text())
            
            return {
                "proof": proof_data,
                "publicSignals": public_data
            }
    
    def verify_proof(self, proof: Dict, public_signals: list) -> bool:
        """
        Verify a zero-knowledge proof.
        
        Args:
            proof: The proof object
            public_signals: List of public signals
        
        Returns:
            True if proof is valid, False otherwise
        """
        if not self._check_dependencies():
            raise HTTPException(
                status_code=503,
                detail="ZK dependencies (circom, snarkjs) not available."
            )
        
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            
            # Write proof and public signals to files
            proof_path = tmp_path / "proof.json"
            public_path = tmp_path / "public.json"
            proof_path.write_text(json.dumps(proof))
            public_path.write_text(json.dumps(public_signals))
            
            # We need the verification key - for now, generate it on the fly
            # In production, you'd want to store this securely
            circuit_path = tmp_path / "budget.circom"
            if self.circuit_file.exists():
                circuit_content = self.circuit_file.read_text()
                circuit_path.write_text(circuit_content)
                
                r1cs_path, wasm_path = self._compile_circuit(circuit_path, tmp_path)
                ptau_path, zkey_path = self._setup_circuit(r1cs_path, tmp_path)
                
                # Export verification key
                vkey_path = tmp_path / "verification_key.json"
                cmd = ["snarkjs", "groth16", "export", "verificationkey", str(zkey_path), str(vkey_path)]
                result = subprocess.run(cmd, capture_output=True, text=True)
                
                if result.returncode != 0:
                    raise HTTPException(
                        status_code=500,
                        detail=f"Verification key export failed: {result.stderr}"
                    )
                
                # Verify proof
                cmd = [
                    "snarkjs", "groth16", "verify",
                    str(vkey_path),
                    str(public_path),
                    str(proof_path)
                ]
                
                result = subprocess.run(cmd, capture_output=True, text=True)
                return result.returncode == 0
        
        return False

# Global instance
zk_service = ZKService()

