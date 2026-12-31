// Nút ủng hộ, hiện dưới mỗi góp ý.
import { useState } from "react";
import { request } from "../api";
import { ErrorText, Loading, Section, ToggleCount } from "../ui";
import { useLoad } from "../useLoad";

export default function Votes({ parentId }: { parentId: number }) {
  const { data: votes, error: loadError, reload } = useLoad<{ count: number; mine: boolean }>(`/api/votes?parentId=${parentId}`);
  const [error, setError] = useState<string | null>(null);

  async function change(mine: boolean) {
    setError(null);
    try {
      await request(mine ? "PUT" : "DELETE", `/api/votes/${parentId}`);
    } catch (problem) {
      setError((problem as Error).message);
      return;
    }
    await reload();
  }

  return (
    <Section title="Ủng hộ">
      {(!votes || loadError) && <Loading name="votes" error={loadError} onRetry={reload} />}
      {votes && <ToggleCount name="votes" label="Ủng hộ" count={votes.count} mine={votes.mine} onChange={change} />}
      <ErrorText name="votes" message={loadError ? null : error} />
    </Section>
  );
}
