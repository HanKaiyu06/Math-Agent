theorem agentGoal : ¬ (∀ x : Rat, (((x + (1 : Rat)) ^ 3) - (x ^ 3)) = (((6 : Rat) * x) + (1 : Rat))) := by
  intro h
  have bad : (let x : Rat := ((2 : Rat) / 1); (((x + (1 : Rat)) ^ 3) - (x ^ 3)) ≠ (((6 : Rat) * x) + (1 : Rat))) := by decide +kernel
  exact bad (h ((2 : Rat) / 1))
#print axioms agentGoal
