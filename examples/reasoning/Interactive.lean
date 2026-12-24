theorem agentGoal : ∀ x : Rat, (((((2 : Rat) * x) - (1 : Rat)) ^ 2) + ((4 : Rat) * x)) = (((4 : Rat) * (x ^ 2)) + (1 : Rat)) := by
  simp [Rat.pow_succ]
  grind
#print axioms agentGoal
