import { ReplayInspector } from "@/components/ReplayInspector";
import { DecisionsReportsHub } from "@/features/decisions-reports-hub";

export default function Replay() {
  return (
    <div className="mx-auto max-w-[1440px] space-y-6 bg-[#13121B] p-6">
      <h1 className="text-2xl font-semibold text-[#E4E1EE]">Replay &amp; Reports</h1>
      <DecisionsReportsHub />
      <ReplayInspector />
    </div>
  );
}
