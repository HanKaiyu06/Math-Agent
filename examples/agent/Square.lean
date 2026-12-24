theorem agentGoal : ∀ x : Rat, ((x + (1 : Rat)) ^ 2) = (((x ^ 2) + ((2 : Rat) * x)) + (1 : Rat)) := by
  simp [Rat.pow_succ]
  simp [Rat.mul_add]
  grind
#print axioms agentGoal
