def qtLeft (_x : Rat) : Rat := ((_x + (1 : Rat)) ^ 2)
def qtRight (_x : Rat) : Rat := (((_x ^ 2) + ((2 : Rat) * _x)) + (1 : Rat))

theorem qtIdentity : ∀ x : Rat, qtLeft x = qtRight x := by
  intro x
  unfold qtLeft qtRight
  grind
#print axioms qtIdentity

