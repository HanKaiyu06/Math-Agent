abbrev QtPrime (p : Nat) : Prop :=
  2 ≤ p ∧ ∀ d : Fin p, 2 ≤ d.val → p % d.val ≠ 0

def SameThree (m n : Nat) : Prop :=
  ∀ i : Nat, i < 3 → ∀ p : Nat, QtPrime p → ((m+i)%p = 0 ↔ (n+i)%p = 0)

theorem excludesPair (m n i p : Nat) (hi : i < 3) (hp : QtPrime p)
    (hd : ¬ ((m+i)%p = 0 ↔ (n+i)%p = 0)) : ¬ SameThree m n := by
  intro h
  exact hd (h i hi p hp)

theorem qtPair1 : ¬ SameThree 1 2 := by
  exact excludesPair 1 2 0 2 (by decide) (by decide) (by decide)
#print axioms qtPair1

theorem qtPair2 : ¬ SameThree 3 4 := by
  exact excludesPair 3 4 0 2 (by decide) (by decide) (by decide)
#print axioms qtPair2

theorem qtPair3 : ¬ SameThree 6 7 := by
  exact excludesPair 6 7 0 2 (by decide) (by decide) (by decide)
#print axioms qtPair3

theorem qtPair4 : ¬ SameThree 3 8 := by
  exact excludesPair 3 8 0 2 (by decide) (by decide) (by decide)
#print axioms qtPair4

theorem qtPair5 : ¬ SameThree 4 8 := by
  exact excludesPair 4 8 1 3 (by decide) (by decide) (by decide)
#print axioms qtPair5

theorem qtPair6 : ¬ SameThree 9 10 := by
  exact excludesPair 9 10 0 2 (by decide) (by decide) (by decide)
#print axioms qtPair6

theorem qtPair7 : ¬ SameThree 5 14 := by
  exact excludesPair 5 14 0 2 (by decide) (by decide) (by decide)
#print axioms qtPair7

theorem qtPair8 : ¬ SameThree 24 25 := by
  exact excludesPair 24 25 0 2 (by decide) (by decide) (by decide)
#print axioms qtPair8

theorem qtPair9 : ¬ SameThree 12 26 := by
  exact excludesPair 12 26 0 3 (by decide) (by decide) (by decide)
#print axioms qtPair9

theorem qtPair10 : ¬ SameThree 5 48 := by
  exact excludesPair 5 48 0 2 (by decide) (by decide) (by decide)
#print axioms qtPair10

theorem qtPair11 : ¬ SameThree 14 48 := by
  exact excludesPair 14 48 0 3 (by decide) (by decide) (by decide)
#print axioms qtPair11

theorem qtPair12 : ¬ SameThree 34 49 := by
  exact excludesPair 34 49 0 2 (by decide) (by decide) (by decide)
#print axioms qtPair12

theorem qtPair13 : ¬ SameThree 20 54 := by
  exact excludesPair 20 54 0 3 (by decide) (by decide) (by decide)
#print axioms qtPair13

theorem qtPair14 : ¬ SameThree 13 63 := by
  exact excludesPair 13 63 0 3 (by decide) (by decide) (by decide)
#print axioms qtPair14

theorem qtPair15 : ¬ SameThree 55 75 := by
  exact excludesPair 55 75 0 3 (by decide) (by decide) (by decide)
#print axioms qtPair15

theorem qtPair16 : ¬ SameThree 20 98 := by
  exact excludesPair 20 98 0 5 (by decide) (by decide) (by decide)
#print axioms qtPair16

theorem qtPair17 : ¬ SameThree 54 98 := by
  exact excludesPair 54 98 0 3 (by decide) (by decide) (by decide)
#print axioms qtPair17

theorem qtPair18 : ¬ SameThree 33 119 := by
  exact excludesPair 33 119 0 3 (by decide) (by decide) (by decide)
#print axioms qtPair18

theorem qtPair19 : ¬ SameThree 169 323 := by
  exact excludesPair 169 323 0 13 (by decide) (by decide) (by decide)
#print axioms qtPair19

theorem qtPair20 : ¬ SameThree 89 623 := by
  exact excludesPair 89 623 0 7 (by decide) (by decide) (by decide)
#print axioms qtPair20

