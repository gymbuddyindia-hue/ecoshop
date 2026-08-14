/**
 * Who built this. Shown on the two sign-in screens and under the dashboard.
 *
 * Deliberately quiet: small, muted, and below the fold of whatever it sits
 * under. The people using Eco-Shop came to buy vegetables or list produce, and
 * a build credit competing with the sign-in button would be in their way. It is
 * here to be found by someone looking for it, not to be noticed by everyone.
 *
 * The company name and the owner's name, and nothing else. No registration
 * number: a Udyam number is a lookup key into a public register that returns a
 * personal mobile, email and home address, so publishing it on a page every
 * customer can read gives away more than it looks like it does.
 */

export function Credit() {
  return (
    <p className="build-credit">
      <span>
        Built by <strong>GymBuddy India</strong>
      </span>
      <span>Sanin Nisar Fahad</span>
    </p>
  )
}
