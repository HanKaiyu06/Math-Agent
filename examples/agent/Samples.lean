theorem agentGoal : (let x : Rat := ((0 : Rat) / 1); (x ^ 2) = x) ∧ (let x : Rat := ((1 : Rat) / 1); (x ^ 2) = x) := by
  grind
#print axioms agentGoal
