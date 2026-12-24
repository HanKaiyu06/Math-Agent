theorem agentGoal : ∀ x : Rat, ((x - (2 : Rat)) * (x + (2 : Rat))) = ((x ^ 2) - (4 : Rat)) := by
  intro x
  grind
#print axioms agentGoal
