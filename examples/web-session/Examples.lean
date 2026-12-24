theorem qtThird : (77 : Nat) % 7 = 0 ∧ (1217 : Nat) % 7 ≠ 0 := by decide
#print axioms qtThird

theorem qtSquare : 1 + (8 : Nat) * (8 + 2) = (8 + 1) ^ 2 := by decide
#print axioms qtSquare

theorem qtCube : ((2 : Nat) + 1) ^ 3 - 2 ^ 3 = 19 ∧ 6 * (2 : Nat) + 1 = 13 := by decide
#print axioms qtCube
