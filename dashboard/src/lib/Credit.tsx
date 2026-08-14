/**
 * Who built this. Shown on the two sign-in screens and under the dashboard.
 *
 * Deliberately quiet: small, muted, and below the fold of whatever it sits
 * under. The people using Eco-Shop came to buy vegetables or list produce, and
 * a build credit competing with the sign-in button would be in their way. It is
 * here to be found by someone looking for it, not to be noticed by everyone.
 *
 * Only the registration number goes here. The Udyam certificate also carries a
 * personal mobile number, email and home address, and none of that belongs on a
 * page every customer in the panchayat can read.
 */
const UDYAM_NUMBER = 'UDYAM-KL-09-0081529'

export function Credit() {
  return (
    <p className="build-credit">
      <span>
        Built by <strong>GymBuddy India</strong>
      </span>
      <span>Sanin Nisar Fahad</span>
      {UDYAM_NUMBER && <span>Udyam Registration {UDYAM_NUMBER}</span>}
    </p>
  )
}
