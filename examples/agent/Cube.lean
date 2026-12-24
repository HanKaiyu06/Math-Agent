theorem agentGoal : ∀ x : Rat, ((x - (1 : Rat)) ^ 3) = ((((x ^ 3) - ((3 : Rat) * (x ^ 2))) + ((3 : Rat) * x)) - (1 : Rat)) := by
  simp [Rat.pow_succ]
  grind
#print axioms agentGoal
