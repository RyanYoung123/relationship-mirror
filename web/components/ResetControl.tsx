"use client";

interface ResetControlProps {
  onReset: () => void;
}

export default function ResetControl({ onReset }: ResetControlProps) {
  return (
    <button
      type="button"
      className="reset-control"
      data-testid="reset-control"
      onClick={onReset}
    >
      清空并重新开始
    </button>
  );
}
