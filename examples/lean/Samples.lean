def qtLeft (_x : Rat) : Rat := (_x ^ 2)
def qtRight (_x : Rat) : Rat := _x

theorem qtPoint1 : qtLeft ((0 : Rat) / 1) = qtRight ((0 : Rat) / 1) := by
  decide +kernel
#print axioms qtPoint1

theorem qtPoint2 : qtLeft ((1 : Rat) / 1) = qtRight ((1 : Rat) / 1) := by
  decide +kernel
#print axioms qtPoint2

