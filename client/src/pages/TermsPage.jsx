import LegalLayout, { Section } from "./LegalLayout";

export default function TermsPage() {
  return (
    <LegalLayout title="Terms of use">
      <Section title="What this service does">
        <p>
          Fake News Detector uses artificial intelligence to estimate whether a piece of text, a
          link or an image may be misleading. The result is guidance to help you think critically.
          It is not a final ruling on what is true.
        </p>
      </Section>
      <Section title="Your account">
        <p>
          Give accurate details, keep your password to yourself, and use one account per person.
          You are responsible for what happens under your account. Tell the administrator if you
          think someone else has used it.
        </p>
      </Section>
      <Section title="Using the service fairly">
        <p>
          Do not submit unlawful content, try to break into the system or other people's accounts,
          or overload the service. Limits apply to how often some actions can be repeated, to keep
          the service available for everyone.
        </p>
      </Section>
      <Section title="Results can be wrong">
        <p>
          The system can make mistakes. Check important claims against reliable sources before you
          rely on or share them. We are not responsible for decisions made only on the basis of a
          result.
        </p>
      </Section>
      <Section title="Suspension">
        <p>
          An administrator can suspend or close an account that is used against these terms.
        </p>
      </Section>
      <Section title="Changes">
        <p>These terms may change. You will be asked to accept them again if they change in an important way.</p>
      </Section>
    </LegalLayout>
  );
}