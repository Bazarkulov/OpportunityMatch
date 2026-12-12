"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api, errorMessage, requireAuth, StudyPlan } from "@/lib/api";
import { localToday } from "@/lib/format";

/** Loads the study plan for the planner pages; `setPlan` takes the plan that API calls answer with. */
export function usePlan() {
  const router = useRouter();
  const [plan, setPlan] = useState<StudyPlan | null>(null);
  const [loadError, setLoadError] = useState("");

  useEffect(() => {
    requireAuth(router);
    api<StudyPlan>(`/api/planner/plan?today=${localToday()}`)
      .then(setPlan)
      .catch((e) => setLoadError(errorMessage(e, "Could not load your study plan.")));
  }, [router]);

  return { plan, setPlan, loadError };
}

/** Runs one API action with a busy flag and an error message. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function run<T>(action: () => Promise<T>, onDone?: (value: T) => void) {
    setBusy(true); setError("");
    try {
      const value = await action();
      onDone?.(value);
      return true;
    } catch (e) {
      setError(errorMessage(e));
      return false;
    } finally {
      setBusy(false);
    }
  }

  return { busy, error, run };
}
