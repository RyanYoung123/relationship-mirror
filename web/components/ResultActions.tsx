interface ResultActionsProps {
  onReread: () => void;
  onSupplement: () => void;
  onReturn: () => void;
}

export default function ResultActions({
  onReread,
  onSupplement,
  onReturn,
}: ResultActionsProps) {
  return (
    <div className="result-actions" data-testid="result-actions">
      <button type="button" className="secondary" onClick={onReread}>
        再看一遍
      </button>
      <button type="button" className="secondary" onClick={onSupplement}>
        补充信息
      </button>
      <button type="button" className="primary" onClick={onReturn}>
        回到现实
      </button>
    </div>
  );
}
