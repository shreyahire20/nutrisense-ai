/** Root: picks the screen from auth state (NUTRI-10 AC-6), the meal-photo flow (NUTRI-11 AC-10),
 * the diet-plan flow (NUTRI-13 AC-12) and the checklist/history/dashboard (NUTRI-14 AC-10). */
import { useCallback, useState, type ReactNode } from "react";
import {
  getChecklist,
  getMealHistory,
  getNutritionSummary,
  getPreferenceOptions,
  setChecklistSlot,
  updatePreferences,
} from "./api/client";
import { AuthProvider, useAuth } from "./auth/AuthContext";
import MealPhotoFlow from "./meal/MealPhotoFlow";
import DietPlanFlow from "./plan/DietPlanFlow";
import ChecklistScreen from "./screens/ChecklistScreen";
import DashboardScreen from "./screens/DashboardScreen";
import HistoryScreen from "./screens/HistoryScreen";
import HomeScreen from "./screens/HomeScreen";
import LoginScreen from "./screens/LoginScreen";
import OnboardingScreen from "./screens/OnboardingScreen";
import { Loading, NavDirectionProvider, Screen, type NavDirection } from "./ui";

type View = "home" | "log-meal" | "diet-plan" | "checklist" | "history" | "dashboard";

function Screens() {
  const { user, loading, login, signup, logout, setUser } = useAuth();
  const [{ view, direction }, setNav] = useState<{ view: View; direction: NavDirection }>({
    view: "home",
    direction: "none",
  });
  // Going home pops back; anything else pushes forward (spatial consistency, apple-design §7).
  const setView = useCallback(
    (next: View) => setNav({ view: next, direction: next === "home" ? "pop" : "push" }),
    [],
  );
  const home = useCallback(() => setView("home"), [setView]);
  const submitPreferences = useCallback(
    async (payload: Parameters<typeof updatePreferences>[0]) => {
      setUser(await updatePreferences(payload));
    },
    [setUser],
  );

  if (loading) {
    return (
      <Screen hero title="NutriSense AI">
        <Loading>Loading…</Loading>
      </Screen>
    );
  }
  if (!user) return <LoginScreen onLogin={login} onSignup={signup} />;
  if (!user.onboarding_completed) {
    return <OnboardingScreen loadOptions={getPreferenceOptions} onSubmit={submitPreferences} />;
  }

  let screen: ReactNode;
  if (view === "log-meal") screen = <MealPhotoFlow onExit={home} />;
  else if (view === "diet-plan") screen = <DietPlanFlow onExit={home} />;
  else if (view === "checklist") {
    screen = <ChecklistScreen load={getChecklist} setSlot={setChecklistSlot} onBack={home} />;
  } else if (view === "history") screen = <HistoryScreen load={getMealHistory} onBack={home} />;
  else if (view === "dashboard") screen = <DashboardScreen load={getNutritionSummary} onBack={home} />;
  else {
    screen = (
      <HomeScreen
        user={user}
        onLogout={logout}
        onLogMeal={() => setView("log-meal")}
        onUploadPlan={() => setView("diet-plan")}
        onOpenChecklist={() => setView("checklist")}
        onOpenHistory={() => setView("history")}
        onOpenDashboard={() => setView("dashboard")}
      />
    );
  }
  return <NavDirectionProvider value={direction}>{screen}</NavDirectionProvider>;
}

export default function App() {
  return (
    <AuthProvider>
      <Screens />
    </AuthProvider>
  );
}
