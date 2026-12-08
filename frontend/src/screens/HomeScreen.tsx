/** Home after login: the two upload entry points (WP3, WP5) and the three WP6 screens —
 * today's checklist (FR-24), meal history (FR-27) and the nutrition dashboard (FR-28). */
import { useEffect, useState } from "react";
import { getActiveDietPlan, type DietPlanOut, type User } from "../api/client";
import { Button, ListGroup, ListRow, Screen } from "../ui";

interface Props {
  user: User;
  onLogout: () => void;
  onLogMeal: () => void;
  onUploadPlan: () => void;
  onOpenChecklist: () => void;
  onOpenHistory: () => void;
  onOpenDashboard: () => void;
}

export default function HomeScreen({
  user,
  onLogout,
  onLogMeal,
  onUploadPlan,
  onOpenChecklist,
  onOpenHistory,
  onOpenDashboard,
}: Props) {
  const [plan, setPlan] = useState<DietPlanOut | null>(null);

  useEffect(() => {
    let cancelled = false;
    // A 404 simply means no plan yet; other failures are not worth an alert on the home screen.
    getActiveDietPlan()
      .then((active) => {
        if (!cancelled) setPlan(active);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  const slots = plan?.checklist_template?.slots.length ?? 0;

  return (
    <Screen
      title="NutriSense AI"
      trailing={
        <Button variant="plain" onClick={onLogout}>
          Log out
        </Button>
      }
      subtitle={
        <>
          Signed in as <strong>{user.email}</strong>.
        </>
      }
    >
      <div className="stack" data-gap="sm">
        <Button size="large" block icon="camera" onClick={onLogMeal}>
          Log a meal from a photo
        </Button>
        <Button size="large" block variant="tinted" icon="document" onClick={onUploadPlan}>
          Upload a diet plan
        </Button>
      </div>
      <ListGroup
        header="Your day"
        footer={
          plan
            ? `Active plan: ${slots === 1 ? "1 daily slot" : `${slots} daily slots`}.`
            : "Upload a diet plan to get a daily checklist."
        }
      >
        <ListRow icon="list" title="Today's checklist" onClick={onOpenChecklist} />
        <ListRow icon="clock" title="Meal history" onClick={onOpenHistory} />
        <ListRow icon="chart" title="Nutrition dashboard" onClick={onOpenDashboard} />
      </ListGroup>
    </Screen>
  );
}
