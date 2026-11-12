import type { CrisisResponse } from "@/lib/types";

export default function SafetyNotice({ data }: { data: CrisisResponse }) {
  return (
    <section className="safety" data-testid="safety-view" role="alert">
      <p className="eyebrow">安全提示</p>
      <h1>先照顾好你自己</h1>
      <p className="safety-message">{data.message}</p>

      <ul className="hotline-list">
        {data.hotlines.map((hotline) => (
          <li key={hotline.phone} className="hotline">
            <div>
              <strong>{hotline.name}</strong>
              <span className="hotline-phone">
                <a href={`tel:${hotline.phone}`}>{hotline.phone}</a>
              </span>
            </div>
            <p>{hotline.note}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}
