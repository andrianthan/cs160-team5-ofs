// BR-3: the most one Order can weigh. Display only; the backend enforces it (Config.TRIP_MAX_WEIGHT_LB).
export const MAX_ORDER_WEIGHT_LB = 200;
const WARN_WEIGHT_LB = 180;

export default function OrderWeightBar({ weightLb }: { weightLb: number }) {
    const remaining = MAX_ORDER_WEIGHT_LB - weightLb;

    let barColor = "bg-brand-600";
    let textColor = "text-brand-900/60";
    let note = `${remaining.toFixed(1)} lb remaining`;

    if (remaining < 0) {
        barColor = "bg-red-500";
        textColor = "text-red-700";
        note = `Over the ${MAX_ORDER_WEIGHT_LB} lb limit`;
    } else if (remaining === 0) {
        barColor = "bg-red-500";
        textColor = "text-red-700";
        note = `${MAX_ORDER_WEIGHT_LB} lb limit reached`;
    } else if (weightLb >= WARN_WEIGHT_LB) {
        barColor = "bg-yellow-500";
        textColor = "text-yellow-800";
        note = `Approaching the limit: ${note}`;
    }

    return (
        <div className="text-sm">
            <div className="flex justify-between">
                <span>Order Weight</span>
                <span>
                    {weightLb.toFixed(1)} / {MAX_ORDER_WEIGHT_LB} lb
                </span>
            </div>
            {/* Decorative: the text above and below says the same thing. */}
            <div
                aria-hidden="true"
                className="mt-2 h-2 overflow-hidden rounded-full bg-brand-100"
            >
                <div
                    className={`h-full rounded-full transition-all ${barColor}`}
                    style={{
                        width: `${Math.min(100, (weightLb / MAX_ORDER_WEIGHT_LB) * 100)}%`,
                    }}
                />
            </div>
            <p role="status" className={`mt-1 text-xs ${textColor}`}>
                {note}
            </p>
        </div>
    );
}
