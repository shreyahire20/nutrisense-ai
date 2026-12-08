/** Shown after a plan is confirmed (FR-23): it is now the daily checklist template. */
import type { DietPlanOut } from "../api/client";
import { Button, EmptyState, Icon, Screen } from "../ui";

interface Props {
  plan: DietPlanOut;
  onDone: () => void;
}

export default function PlanActivatedScreen({ plan, onDone }: Props) {
  const slots = plan.checklist_template?.slots.length ?? 0;
  return (
    <Screen
      title={
        <>
          Your plan is active <Icon name="check-circle" size={30} />
        </>
      }
      actions={
        <Button size="large" block onClick={onDone}>
          Done
        </Button>
      }
    >
      <EmptyState
        icon="list"
        title={slots === 1 ? "1 daily slot" : `${slots} daily slots`}
        message="They will appear on your checklist each day. Tick them off as you go."
      />
    </Screen>
  );
}
