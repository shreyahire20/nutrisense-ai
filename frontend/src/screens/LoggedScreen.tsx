/** Shown after confirmation (FR-11): the meal is in history with its timestamp and the
 * nutrition each item traces to in the food database (FR-10).
 *
 * Confirming a meal is the triggering event for the one contextual quick-tap question
 * (FR-25), so the prompt lives here and is linked to this meal (FR-26). */
import {
  answerQuickTap,
  getNextQuickTap,
  type FoodItemOut,
  type MealLogOut,
  type Nutrition,
} from "../api/client";
import QuickTapPrompt from "../quicktap/QuickTapPrompt";
import { Button, Card, Icon, ListGroup, ListRow, MacroBar, Notice, Screen, StatValue, Text } from "../ui";

interface Props {
  meal: MealLogOut;
  onLogAnother: () => void;
  onDone: () => void;
}

function macros(n: Nutrition): string {
  return `${Math.round(n.calories)} kcal · ${n.protein_g} g protein · ${n.carbs_g} g carbs · ${n.fat_g} g fat`;
}

function portionOf(item: FoodItemOut): string {
  return `${item.portion.size}${item.portion.grams ? ` (${item.portion.grams} g)` : ""}`;
}

export default function LoggedScreen({ meal, onLogAnother, onDone }: Props) {
  const time = new Date(meal.logged_at).toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
  });
  const total = meal.total_nutrition;
  const fromDatabase = meal.items.some((item) => item.nutrition !== null);
  return (
    <Screen
      title={
        <>
          Meal logged <Icon name="check-circle" size={30} />
        </>
      }
      subtitle={
        <>
          Saved at <strong>{time}</strong> with {meal.items.length}{" "}
          {meal.items.length === 1 ? "item" : "items"}.
        </>
      }
      actions={
        <>
          <Button size="large" block onClick={onLogAnother}>
            Log another
          </Button>
          <Button variant="plain" block onClick={onDone}>
            Done
          </Button>
        </>
      }
    >
      <div className="stack">
        {total && (
          <Card>
            <div className="stack">
              <StatValue value={Math.round(total.calories)} unit="kcal" label="This meal" />
              <MacroBar nutrition={total} />
              <Text variant="footnote">
                <strong>Total:</strong> {macros(total)}
              </Text>
            </div>
          </Card>
        )}
        {meal.message && <Notice tone="warning">{meal.message}</Notice>}
        <ListGroup header="Items" footer={fromDatabase ? "Values from USDA FoodData Central" : undefined}>
          {meal.items.map((item) => (
            <ListRow
              key={item.id}
              title={`${item.label} · ${portionOf(item)}`}
              detail={item.nutrition ? macros(item.nutrition) : `No nutrition data found for ${item.label}`}
            />
          ))}
        </ListGroup>
        <QuickTapPrompt mealId={meal.id} load={getNextQuickTap} submit={answerQuickTap} />
      </div>
    </Screen>
  );
}
