import { Seal } from "./ui";

export default function CertificatePreview() {
  return (
    <div className="cert">
      <div className="cert-inner">
        <span className="cert-corner tl" />
        <span className="cert-corner tr" />
        <span className="cert-corner bl" />
        <span className="cert-corner br" />
        <div className="cert-kicker">Certificate of Achievement</div>
        <div className="cert-title">CertGen</div>
        <div className="cert-name">Ada Lovelace</div>
        <div className="cert-rule">
          <Seal size={22} />
        </div>
        <div className="cert-body">
          for outstanding participation in the
          <br />
          <em>Certificate Design Workshop</em>
        </div>
        <div className="cert-foot">
          <span>December 2026</span>
          <span>ID CG-0001</span>
        </div>
      </div>
    </div>
  );
}
