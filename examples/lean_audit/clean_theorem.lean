-- Clean Lean 4 theorem with zero sorry, admit, custom axiom, or unsafe constructs.
theorem add_zero_nat (n : Nat) : n + 0 = n := by
  rfl

theorem mul_one_nat (n : Nat) : n * 1 = n := by
  exact Nat.mul_one n
