abbrev QtPrime (p : Nat) : Prop :=
  2 ≤ p ∧ ∀ d : Fin p, 2 ≤ d.val → p % d.val ≠ 0

def SameThree (m n : Nat) : Prop :=
  ∀ i : Nat, i < 3 → ∀ p : Nat, QtPrime p → ((m+i)%p = 0 ↔ (n+i)%p = 0)

theorem excludesPair (m n i p : Nat) (hi : i < 3) (hp : QtPrime p)
    (hd : ¬ ((m+i)%p = 0 ↔ (n+i)%p = 0)) : ¬ SameThree m n := by
  intro h
  exact hd (h i hi p hp)

theorem agentGoal : ¬ SameThree 75 1215 := by
  exact excludesPair 75 1215 2 11 (by decide) (by decide) (by decide)
#print axioms agentGoal
