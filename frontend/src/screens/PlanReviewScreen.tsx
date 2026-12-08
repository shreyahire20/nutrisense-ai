/**
 * Side-by-side review of an extracted diet plan (FR-21, FR-22, NFR-05): the PDF on one side,
 * the editable rules on the other. Every extracted row shows its confidence; rows the user adds
 * say so. Nothing reaches the API until "Confirm plan" (NFR-04). Text inputs are deliberate
 * here – adjusting a target needs typing (specs/NUTRI-13.md open question 4).
 */
import { useState } from "react";
import type {
  DietPlanOut,
  ExtractResponse,
  PlanConfirmRequest,
  RestrictionKind,
} from "../api/client";
import {
  addItem,
  addRestriction,
  addSlot,
  addTarget,
  canConfirm,
  initPlanReview,
  removeItem,
  removeRestriction,
  removeSlot,
  removeTarget,
  toConfirmRequest,
  updateItem,
  updateRestriction,
  updateSlot,
  updateTarget,
  type Origin,
} from "../plan/planReview";
import {
  Button,
  Card,
  Chip,
  ConfidenceBadge,
  Field,
  IconButton,
  Input,
  Notice,
  PdfPreview,
  Screen,
  Section,
  Select,
  Text,
} from "../ui";

interface Props {
  extraction: ExtractResponse;
  previewUrl: string | null;
  confirm: (payload: PlanConfirmRequest) => Promise<DietPlanOut>;
  onConfirmed: (plan: DietPlanOut) => void;
  onBack: () => void;
}

const KINDS: { value: RestrictionKind; label: string }[] = [
  { value: "allergy", label: "Allergy" },
  { value: "avoid", label: "Avoid" },
  { value: "limit", label: "Limit" },
  { value: "other", label: "Other" },
];

function OriginBadge({ origin }: { origin: Origin }) {
  if (origin === "user") return <ConfidenceBadge band="user" />;
  return <ConfidenceBadge band={origin.band} confidence={origin.confidence} />;
}

export default function PlanReviewScreen({
  extraction,
  previewUrl,
  confirm,
  onConfirmed,
  onBack,
}: Props) {
  const [state, setState] = useState(() => initPlanReview(extraction));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleConfirm() {
    setBusy(true);
    setError(null);
    try {
      onConfirmed(await confirm(toConfirmRequest(state, extraction.file_ref)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "We couldn't save this plan.");
      setBusy(false);
    }
  }

  return (
    <Screen
      wide
      title="Check your plan"
      back={{ label: "Back", onClick: onBack }}
      subtitle="Compare what we read with your PDF. Edit anything that's wrong – only what you confirm is saved."
      actions={
        <>
          {error && <Notice tone="error">{error}</Notice>}
          <Button size="large" block disabled={busy || !canConfirm(state)} onClick={handleConfirm}>
            {busy ? "Saving…" : "Confirm plan"}
          </Button>
          <Text variant="footnote">
            Confirming activates this plan as your daily checklist. You can upload a new plan any
            time.
          </Text>
        </>
      }
    >
      <div className="stack">
        {extraction.warnings.map((warning) => (
          <Notice key={warning} tone="warning">
            {warning}
          </Notice>
        ))}

        <div className="split">
          <div>
            {previewUrl ? (
              <PdfPreview title="Your diet plan" src={previewUrl} />
            ) : (
              <Notice tone="info">PDF preview unavailable in this browser.</Notice>
            )}
          </div>

          <div>
            <Section title="Meal slots">
              <div className="stack" data-gap="sm">
                {state.slots.map((slot) => (
                  <Card key={slot.id}>
                    <div className="stack" data-gap="sm">
                      <div className="cluster">
                        <div className="grow">
                          <Field
                            label="Meal"
                            type="text"
                            value={slot.name}
                            aria-label="Meal name"
                            placeholder="e.g. Breakfast"
                            onChange={(e) =>
                              setState((s) => updateSlot(s, slot.id, { name: e.target.value }))
                            }
                          />
                        </div>
                        <div className="narrow">
                          <Field
                            label="Time"
                            type="text"
                            value={slot.time_hint}
                            aria-label="Time"
                            placeholder="7:30"
                            onChange={(e) =>
                              setState((s) => updateSlot(s, slot.id, { time_hint: e.target.value }))
                            }
                          />
                        </div>
                        <OriginBadge origin={slot.origin} />
                      </div>
                      <ul className="stack" data-gap="sm">
                        {slot.items.map((item) => (
                          <li key={item.id} className="stack" data-gap="sm">
                            <Input
                              type="text"
                              value={item.text}
                              aria-label={
                                item.origin === "user" && item.text === "" ? "New item" : "Item"
                              }
                              placeholder="e.g. oats 60 g with skimmed milk"
                              onChange={(e) =>
                                setState((s) => updateItem(s, slot.id, item.id, e.target.value))
                              }
                            />
                            <div className="row">
                              <OriginBadge origin={item.origin} />
                              <IconButton
                                icon="minus-circle"
                                tone="destructive"
                                label={`Remove item ${item.text || "(blank)"}`}
                                onClick={() => setState((s) => removeItem(s, slot.id, item.id))}
                              />
                            </div>
                          </li>
                        ))}
                      </ul>
                      <div className="row">
                        <Chip icon="plus" onClick={() => setState((s) => addItem(s, slot.id))}>
                          Add item
                        </Chip>
                        <Button
                          variant="destructive"
                          aria-label={`Remove slot ${slot.name || "(blank)"}`}
                          onClick={() => setState((s) => removeSlot(s, slot.id))}
                        >
                          Remove slot
                        </Button>
                      </div>
                    </div>
                  </Card>
                ))}
                <div>
                  <Chip icon="plus" onClick={() => setState(addSlot)}>
                    Add slot
                  </Chip>
                </div>
              </div>
            </Section>

            <Section title="Daily targets">
              <Card>
                <ul className="stack" data-gap="sm">
                  {state.targets.map((target) => (
                    <li key={target.id} className="stack" data-gap="sm">
                      <div className="cluster">
                        <div className="grow">
                          <Input
                            type="text"
                            value={target.name}
                            aria-label="Target name"
                            placeholder="e.g. protein"
                            onChange={(e) =>
                              setState((s) => updateTarget(s, target.id, { name: e.target.value }))
                            }
                          />
                        </div>
                        <div className="narrow">
                          <Input
                            type="text"
                            inputMode="decimal"
                            value={target.value}
                            aria-label="Target value"
                            placeholder="0"
                            onChange={(e) =>
                              setState((s) => updateTarget(s, target.id, { value: e.target.value }))
                            }
                          />
                        </div>
                        <div className="narrow">
                          <Input
                            type="text"
                            value={target.unit}
                            aria-label="Unit"
                            placeholder="g"
                            onChange={(e) =>
                              setState((s) => updateTarget(s, target.id, { unit: e.target.value }))
                            }
                          />
                        </div>
                      </div>
                      <div className="row">
                        <OriginBadge origin={target.origin} />
                        <IconButton
                          icon="minus-circle"
                          tone="destructive"
                          label={`Remove target ${target.name || "(blank)"}`}
                          onClick={() => setState((s) => removeTarget(s, target.id))}
                        />
                      </div>
                    </li>
                  ))}
                  <li>
                    <Chip icon="plus" onClick={() => setState(addTarget)}>
                      Add target
                    </Chip>
                  </li>
                </ul>
              </Card>
            </Section>

            <Section title="Restrictions">
              <Card>
                <ul className="stack" data-gap="sm">
                  {state.restrictions.map((restriction) => (
                    <li key={restriction.id} className="stack" data-gap="sm">
                      <div className="cluster">
                        <div className="grow">
                          <Input
                            type="text"
                            value={restriction.text}
                            aria-label="Restriction"
                            placeholder="e.g. no dairy"
                            onChange={(e) =>
                              setState((s) =>
                                updateRestriction(s, restriction.id, { text: e.target.value }),
                              )
                            }
                          />
                        </div>
                        <div>
                          <Select
                            value={restriction.kind}
                            aria-label="Kind"
                            onChange={(e) =>
                              setState((s) =>
                                updateRestriction(s, restriction.id, {
                                  kind: e.target.value as RestrictionKind,
                                }),
                              )
                            }
                          >
                            {KINDS.map((k) => (
                              <option key={k.value} value={k.value}>
                                {k.label}
                              </option>
                            ))}
                          </Select>
                        </div>
                      </div>
                      <div className="row">
                        <OriginBadge origin={restriction.origin} />
                        <IconButton
                          icon="minus-circle"
                          tone="destructive"
                          label={`Remove restriction ${restriction.text || "(blank)"}`}
                          onClick={() => setState((s) => removeRestriction(s, restriction.id))}
                        />
                      </div>
                    </li>
                  ))}
                  <li>
                    <Chip icon="plus" onClick={() => setState(addRestriction)}>
                      Add restriction
                    </Chip>
                  </li>
                </ul>
              </Card>
            </Section>
          </div>
        </div>
      </div>
    </Screen>
  );
}
