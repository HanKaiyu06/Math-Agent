abbrev QtPrime (p : Nat) : Prop :=
  2 ≤ p ∧ ∀ d : Fin p, 2 ≤ d.val → p % d.val ≠ 0

def SameThree (m n : Nat) : Prop :=
  ∀ i : Nat, i < 3 → ∀ p : Nat, QtPrime p → ((m+i)%p = 0 ↔ (n+i)%p = 0)

theorem excludesPair (m n i p : Nat) (hi : i < 3) (hp : QtPrime p)
    (hd : ¬ ((m+i)%p = 0 ↔ (n+i)%p = 0)) : ¬ SameThree m n := by
  intro h
  exact hd (h i hi p hp)

theorem qtPair1 : ¬ SameThree 2 8 := by
  exact excludesPair 2 8 2 5 (by decide) (by decide) (by decide)
#print axioms qtPair1

theorem qtPair2 : ¬ SameThree 6 48 := by
  exact excludesPair 6 48 2 5 (by decide) (by decide) (by decide)
#print axioms qtPair2

theorem qtPair3 : ¬ SameThree 14 224 := by
  exact excludesPair 14 224 2 113 (by decide) (by decide) (by decide)
#print axioms qtPair3

theorem qtPair4 : ¬ SameThree 30 960 := by
  exact excludesPair 30 960 2 13 (by decide) (by decide) (by decide)
#print axioms qtPair4

theorem qtPair5 : ¬ SameThree 75 1215 := by
  exact excludesPair 75 1215 2 7 (by decide) (by decide) (by decide)
#print axioms qtPair5

theorem qtPair6 : ¬ SameThree 62 3968 := by
  exact excludesPair 62 3968 2 5 (by decide) (by decide) (by decide)
#print axioms qtPair6

