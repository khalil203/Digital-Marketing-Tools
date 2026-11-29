import Link from "next/link";

export const metadata = { title: "Privacy notice — Thai Creator Intelligence" };

const OPERATOR = process.env.NEXT_PUBLIC_OPERATOR_NAME || "[Operator name — set NEXT_PUBLIC_OPERATOR_NAME]";
const CONTACT = process.env.NEXT_PUBLIC_PRIVACY_EMAIL || "[privacy contact email — set NEXT_PUBLIC_PRIVACY_EMAIL]";

export default function Privacy() {
  return (
    <article className="mx-auto max-w-3xl space-y-4 text-sm leading-relaxed text-slate-700">
      <p className="rounded-lg bg-amber-50 p-3 text-amber-900">Template prepared with Thailand&apos;s PDPA in mind. It is not legal advice; have it reviewed by a Thai data-protection lawyer before going live.</p>
      <h1 className="text-2xl font-bold text-slate-900">Privacy notice</h1>
      <p className="text-xs text-slate-500">Version 2026-11 · Data controller: {OPERATOR} · Contact: {CONTACT}</p>

      <h2 className="pt-2 text-lg font-semibold text-slate-900">1. What this platform does</h2>
      <p>It helps marketing agencies find content creators in Thailand, understand documented creator–brand relationships, and plan campaigns.</p>

      <h2 className="pt-2 text-lg font-semibold text-slate-900">2. What we collect</h2>
      <ul className="list-disc space-y-1 pl-5">
        <li><b>Public professional information</b> about creators: name or display name, public usernames, profile links, public follower and engagement figures, content category, general location (province/city), and public business contact channels.</li>
        <li><b>Public evidence</b> of brand relationships (for example a sponsored-post label or a press release), always stored with its source link and date.</li>
        <li><b>Information creators give us</b> through the submission form or the creator portal, with their consent.</li>
        <li><b>Platform users</b>: email address, role and an audit log of actions.</li>
      </ul>
      <p>We do <b>not</b> collect private personal contact details, passwords for social-media accounts, private-account content or sensitive personal data, and we do not guess nationality or other personal characteristics.</p>

      <h2 className="pt-2 text-lg font-semibold text-slate-900">3. Why and on what legal basis</h2>
      <ul className="list-disc space-y-1 pl-5">
        <li>Listing public professional information for business matching — <b>legitimate interest</b>, limited to what creators have made public for professional purposes.</li>
        <li>Information you submit, and data you authorise us to receive from your accounts (for example which brands you follow) — <b>consent</b>, which you can withdraw at any time.</li>
        <li>Platform user accounts — <b>contract</b> and security.</li>
      </ul>

      <h2 className="pt-2 text-lg font-semibold text-slate-900">4. Where data comes from</h2>
      <p>Official platform APIs used within their terms, approved data providers under licence, public web pages (respecting robots.txt), and creators themselves. Each record shows its source.</p>

      <h2 className="pt-2 text-lg font-semibold text-slate-900">5. How long we keep it</h2>
      <p>Unverified relationship findings expire after 12 months. Rejected submissions and research findings are deleted after 90 days. Consents last 24 months unless renewed. Data from platform APIs is refreshed or deleted as their terms require.</p>

      <h2 className="pt-2 text-lg font-semibold text-slate-900">6. Who sees it</h2>
      <p>Only authorised users of the platform (researchers, marketing managers and administrators). We do not sell personal data. Service providers (database hosting, application hosting and — when enabled — AI processing) act on our instructions.</p>

      <h2 className="pt-2 text-lg font-semibold text-slate-900">7. Your rights</h2>
      <p>Under the PDPA you may request access to and a copy of your data, correction, deletion, restriction, objection, and data portability, and you may withdraw consent. Creators who claim their profile can do most of this themselves in the <Link className="text-indigo-600 hover:underline" href="/portal">creator portal</Link>; otherwise contact {CONTACT}. You may also complain to the Personal Data Protection Committee (PDPC).</p>

      <h2 className="pt-2 text-lg font-semibold text-slate-900">8. Security</h2>
      <p>Encrypted connections (HTTPS), role-based access, audit logs, rate limiting and database access restricted to the application.</p>
      <p className="pt-4"><Link href="/submit" className="btn">Creators: submit your profile</Link></p>
    </article>
  );
}
