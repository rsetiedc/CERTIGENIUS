import { Link } from "react-router-dom";
import { EmptyState, PageHeader } from "../components/ui";

export default function NotFound() {
  return (
    <>
      <PageHeader kicker="404" title="Page not found" subtitle="That page doesn't exist in the studio." />
      <EmptyState
        title="Nothing here"
        action={<Link className="btn btn-primary btn-sm" to="/">Back to dashboard</Link>}
      >
        Check the address or return to the dashboard.
      </EmptyState>
    </>
  );
}
