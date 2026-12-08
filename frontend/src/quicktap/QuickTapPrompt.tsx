/** One contextual question after a meal is logged (FR-25, FR-26, NFR-09; NUTRI-14 AC-10).
 *
 * Options are buttons and nothing else — there is deliberately no input element here, which is
 * what NFR-09 means by "never require typed input". The API decides whether there is anything
 * to ask, so the prompt cannot reappear for a meal that was already answered. */
import { useEffect, useState } from "react";
import type { LinkedEntityType, QuickTapQuestion } from "../api/client";
import { Card, Chip, Notice, Text } from "../ui";

interface Props {
  mealId: string;
  load: (
    trigger: "meal_logged",
    entityType: LinkedEntityType,
    entityId: string,
  ) => Promise<{ question: QuickTapQuestion | null }>;
  submit: (payload: {
    question_id: string;
    option_value: string;
    linked_entity_type: LinkedEntityType;
    linked_entity_id: string;
  }) => Promise<unknown>;
}

export default function QuickTapPrompt({ mealId, load, submit }: Props) {
  const [question, setQuestion] = useState<QuickTapQuestion | null>(null);
  const [answered, setAnswered] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let cancelled = false;
    load("meal_logged", "meal_log", mealId)
      .then((result) => {
        if (!cancelled) setQuestion(result.question);
      })
      .catch(() => {
        // A question we cannot fetch is simply not asked; it must never block the meal flow.
      });
    return () => {
      cancelled = true;
    };
  }, [load, mealId]);

  async function answer(optionValue: string) {
    if (!question) return;
    setBusy(true);
    setError(null);
    try {
      await submit({
        question_id: question.id,
        option_value: optionValue,
        linked_entity_type: "meal_log",
        linked_entity_id: mealId,
      });
      setAnswered(true);
    } catch {
      setError("We couldn't save that answer. Tap again to retry.");
    } finally {
      setBusy(false);
    }
  }

  if (answered) return <Text variant="secondary">Thanks — noted.</Text>;
  if (!question) return null;

  return (
    <Card as="section">
      <div className="stack" data-gap="sm">
        <Text variant="headline">{question.prompt}</Text>
        {error && <Notice tone="error">{error}</Notice>}
        <div className="cluster">
          {question.options.map((option) => (
            <Chip key={option.value} disabled={busy} onClick={() => answer(option.value)}>
              {option.label}
            </Chip>
          ))}
        </div>
      </div>
    </Card>
  );
}
