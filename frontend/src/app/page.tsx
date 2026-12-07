import { AppLayout } from "@/components/layout/AppLayout";
import { ChatWorkspace } from "@/components/features/chat/ChatWorkspace";
import { ContextPanel } from "@/components/features/chat/ContextPanel";

export default function Home() {
  return (
    <AppLayout>
      <ChatWorkspace />
    </AppLayout>
  );
}
