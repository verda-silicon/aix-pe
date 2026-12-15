The checker is the contract in executable form (one call per clock cycle, checks against the start-of-cycle state, the events applied together: clauses CT-1 to CT-7).
One change was made to it after step D1 and is recorded here: the control channel of a port that is not open is not served. The contract says so (a control
operation is an operation of an open port: AQ-1, RS-3) and the first version of the checker did not model it; the unit bench never presented such an operation, so no
comparison depended on it. No RTL behaviour was changed to match the checker, and no checker behaviour was changed to match the RTL.

Limit: the unit bench drives the table's event inputs (acceptances, ends, openings, flushes) directly. That the L1's channels and the front PRODUCE those events
correctly is what sections 4 and 5 (group `ownl1`) are for.
