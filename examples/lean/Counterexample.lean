def qtLeft (_x : Rat) : Rat := (((_x + (1 : Rat)) ^ 3) - (_x ^ 3))
def qtRight (_x : Rat) : Rat := (((6 : Rat) * _x) + (1 : Rat))

theorem qtNotIdentity : ¬ (∀ x : Rat, qtLeft x = qtRight x) := by
  intro h
  have bad : qtLeft ((2 : Rat) / 1) ≠ qtRight ((2 : Rat) / 1) := by decide +kernel
  exact bad (h ((2 : Rat) / 1))
#print axioms qtNotIdentity

