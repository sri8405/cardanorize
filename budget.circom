pragma circom 2.0.0;

include "circomlib/circuits/comparators.circom";

// Prove: actualSpend <= budgetLimit
// Public: budgetLimit, campaignHash
// Private: actualSpend

template BudgetCheck() {
    signal input actualSpend;   // private
    signal input budgetLimit;   // public
    signal input campaignHash;  // public (just carried through, not used in constraints)

    signal output ok;

    // We want: actualSpend <= budgetLimit
    // Implemented as: actualSpend < budgetLimit + 1
    component lt = LessThan(32);

    lt.in[0] <== actualSpend;
    lt.in[1] <== budgetLimit + 1;

    // lt.out == 1 if actualSpend < budgetLimit + 1
    ok <== lt.out;

    // Constrain ok to be boolean {0,1}
    ok * (ok - 1) === 0;
}

component main = BudgetCheck();
