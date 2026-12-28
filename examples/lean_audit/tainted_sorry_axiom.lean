-- Intentionally tainted Lean 4 proof sample for testing uncover math audit-lean.
axiom magic_shortcut : ∀ P : Prop, P

theorem fake_riemann_hypothesis (P : Prop) : P := by
  sorry

def sneaky_bool : Bool := by
  native_decide
