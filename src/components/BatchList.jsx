import { Link } from "react-router-dom";
import { formatDate, progressOf } from "../api";
import { Progress, StatusPill } from "./ui";

export default function BatchList({ batches }) {
  return (
    <div className="batch-list">
      {batches.map((b) => {
        const { total, done, pct } = progressOf(b);
        return (
          <Link className="batch-row" to={`/batches/${b.id}`} key={b.id}>
            <div className="batch-main">
              <span className="batch-name">{b.name}</span>
              <span className="batch-meta">
                Batch #{b.id} · {formatDate(b.created_at)}
              </span>
            </div>
            <div className="batch-progress">
              <Progress value={pct} />
              <span className="batch-count">
                {done}/{total}
              </span>
            </div>
            <StatusPill status={b.status} />
          </Link>
        );
      })}
    </div>
  );
}
