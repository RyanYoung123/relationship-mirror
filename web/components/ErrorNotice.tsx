interface ErrorNoticeProps {
  message: string;
  retryable: boolean;
  onRetry: () => void;
  onBack: () => void;
}

export default function ErrorNotice({
  message,
  retryable,
  onRetry,
  onBack,
}: ErrorNoticeProps) {
  return (
    <section className="error-panel" data-testid="error-view" role="alert">
      <p className="eyebrow">分析未完成</p>
      <h1>这次没有生成结果</h1>
      <p>{message}</p>
      <div className="result-actions">
        {retryable ? (
          <button type="button" className="primary" onClick={onRetry}>
            重试
          </button>
        ) : null}
        <button type="button" className="secondary" onClick={onBack}>
          返回输入
        </button>
      </div>
    </section>
  );
}
