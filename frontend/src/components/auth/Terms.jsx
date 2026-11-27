/**
 * Terms on the sign-in card: a tickable agreement, and a short summary with Accept / Decline
 * that opens inside the same card from the "Terms and Conditions" link.
 */
import { motion } from 'framer-motion';
import { Button } from '../ui';

/** A checkbox that can be ticked directly; the underlined link opens the terms with Accept / Decline. */
export function TermsAgreement({ agreed, onChange, onOpen }) {
  return (
    <div className="flex items-start gap-3">
      <input id="agree" type="checkbox" checked={agreed} onChange={(e) => onChange(e.target.checked)}
        aria-describedby="agree-text" className="mt-1 h-5 w-5 shrink-0 cursor-pointer" />
      {/* the link sits outside the labels, so opening the terms never ticks the box */}
      <p id="agree-text" className="text-sm leading-relaxed text-hx-black">
        <label htmlFor="agree" className="cursor-pointer">I agree to the </label>
        <button type="button" onClick={onOpen} className="link font-medium">Terms and Conditions</button>
        <label htmlFor="agree" className="cursor-pointer">
          {' '}and consent to share the data needed for testing, including page text and screenshots with the AI provider when AI is on.
        </label>
      </p>
    </div>
  );
}

const POINTS = [
  ['Authorised testing only', 'Test only websites you are permitted to test, with test accounts and dummy data. The agents submit forms and may complete orders or payments. Misuse is prohibited.'],
  ['AI and results', 'When AI is on, page text and screenshots are sent to the model provider. Results may be incomplete or wrong and must be reviewed.'],
  ['Responsibility', 'Follow your organisation’s security and data policies. Sign-ins and test activity are logged. The application is provided “as is”, without liability for decisions based on its results.'],
];

export function TermsSummary({ onAccept, onDecline }) {
  return (
    <motion.section initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.28, ease: 'easeOut' }}
      aria-labelledby="terms-title" onKeyDown={(e) => e.key === 'Escape' && onDecline()}>
      <h2 id="terms-title" className="text-2xl !text-hx-snow">Terms &amp; Conditions</h2>
      <p className="mt-2 text-sm">By using UX Testing you agree to the following.</p>
      <ol className="mt-4 space-y-3">
        {POINTS.map(([title, text], i) => (
          <li key={title} className="flex gap-3">
            <span aria-hidden="true" className="grid h-6 w-6 shrink-0 place-items-center rounded-full border border-hx-electric font-display text-xs text-hx-electric">{i + 1}</span>
            <span className="text-sm">
              <span className="block font-display font-medium">{title}</span>
              <span className="text-hx-line">{text}</span>
            </span>
          </li>
        ))}
      </ol>
      <p className="mt-4 text-xs text-hx-line">2026 · Draft, not yet approved by Hexaware Legal</p>
      <div className="mt-5 grid grid-cols-2 gap-3">
        {/* focus moves here so keyboard users are taken to the new content */}
        <Button autoFocus onClick={onAccept} className="!rounded-full !border-hx-snow !bg-hx-snow !py-3 !text-hx-dark hover:!bg-hx-light">Accept</Button>
        <Button onClick={onDecline} className="!rounded-full !border-hx-silver !bg-transparent !py-3 !text-hx-snow hover:!border-hx-snow">Decline</Button>
      </div>
    </motion.section>
  );
}
