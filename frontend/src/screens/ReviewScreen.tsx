/**
 * Confirm / correct screen (FR-08, FR-09). Every detected item shows its confidence (NFR-05);
 * low-confidence items are not pre-selected (UT-04). Tap-only: include toggle, small/medium/
 * large portion, alternative-label chips, remove (NFR-09). Nothing is sent until "Confirm
 * meal" (NFR-04).
 */
import { useId, useState } from "react";
import type { AnalyzeResponse, ConfirmRequest, MealLogOut, PortionSize } from "../api/client";
import {
  chooseAlternative,
  initReview,
  removeItem,
  setPortion,
  toConfirmItems,
  toggleInclude,
  type ReviewItem,
} from "../meal/review";
import {
  Button,
  Card,
  Checkbox,
  Chip,
  ConfidenceBadge,
  EmptyState,
  Notice,
  Photo,
  Screen,
  SegmentedControl,
  Text,
} from "../ui";

interface Props {
  analysis: AnalyzeResponse;
  previewUrl?: string | null;
  confirm: (payload: ConfirmRequest) => Promise<MealLogOut>;
  onConfirmed: (meal: MealLogOut) => void;
  onRetake: () => void;
}

const PORTIONS: { value: PortionSize; label: string }[] = [
  { value: "small", label: "Small" },
  { value: "medium", label: "Medium" },
  { value: "large", label: "Large" },
];

function ItemRow({
  item,
  onToggle,
  onPortion,
  onAlternative,
  onRemove,
}: {
  item: ReviewItem;
  onToggle: () => void;
  onPortion: (size: PortionSize) => void;
  onAlternative: (label: string) => void;
  onRemove: () => void;
}) {
  const headingId = useId();
  const group = useId();
  return (
    <Card as="li" muted={!item.included} aria-labelledby={headingId}>
      <div className="stack" data-gap="sm">
        <div className="row">
          <Checkbox checked={item.included} onChange={onToggle}>
            {/* `.item-label` is the E2E suite's hook for the item's current name (ST-01). */}
            <span id={headingId} className="item-label">
              {item.label}
            </span>
          </Checkbox>
          <ConfidenceBadge band={item.confidence_band} confidence={item.confidence} />
        </div>
        {item.confidence_band === "low" && !item.included && (
          <Notice tone="warning" announce={false}>
            Low confidence – tap to include
          </Notice>
        )}
        <SegmentedControl
          mode="radio"
          name={group}
          label="Portion size"
          options={PORTIONS}
          value={item.portion_size}
          onChange={onPortion}
        />
        {item.alternatives.length > 0 && (
          <div className="cluster" aria-label="Not this? Tap the right one">
            <Text as="span" variant="footnote">
              Not this?
            </Text>
            {item.alternatives.map((alt) => (
              <Chip key={alt} onClick={() => onAlternative(alt)}>
                {alt}
              </Chip>
            ))}
          </div>
        )}
        <div className="row" data-justify="end">
          <Button variant="destructive" onClick={onRemove}>
            Remove
          </Button>
        </div>
      </div>
    </Card>
  );
}

export default function ReviewScreen({ analysis, previewUrl, confirm, onConfirmed, onRetake }: Props) {
  const [items, setItems] = useState<ReviewItem[]>(() => initReview(analysis.items));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const included = toConfirmItems(items);

  async function handleConfirm() {
    setError(null);
    setBusy(true);
    try {
      onConfirmed(await confirm({ image_ref: analysis.image_ref, items: included }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "We couldn't save this meal.");
      setBusy(false);
    }
  }

  return (
    <Screen
      title="Check your meal"
      back={{ label: "Retake", onClick: onRetake }}
      actions={
        <>
          {error && <Notice tone="error">{error}</Notice>}
          <Button size="large" block onClick={handleConfirm} disabled={busy || included.length === 0}>
            {busy ? "Saving…" : "Confirm meal"}
          </Button>
        </>
      }
    >
      <div className="stack">
        {previewUrl && <Photo src={previewUrl} alt="Your meal photo" />}
        {items.length === 0 ? (
          <EmptyState
            icon="camera"
            title="No food found"
            message="We couldn't find any food in this photo. Try another angle."
            action={
              <Button variant="tinted" onClick={onRetake}>
                Take another photo
              </Button>
            }
          />
        ) : (
          <>
            <Text variant="secondary">
              Tap to fix anything that's wrong. Nothing is saved until you confirm.
            </Text>
            <ul className="stack" data-gap="sm">
              {items.map((item) => (
                <ItemRow
                  key={item.id}
                  item={item}
                  onToggle={() => setItems((s) => toggleInclude(s, item.id))}
                  onPortion={(size) => setItems((s) => setPortion(s, item.id, size))}
                  onAlternative={(label) => setItems((s) => chooseAlternative(s, item.id, label))}
                  onRemove={() => setItems((s) => removeItem(s, item.id))}
                />
              ))}
            </ul>
          </>
        )}
      </div>
    </Screen>
  );
}
