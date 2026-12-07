import { AppLayout } from "@/components/layout/AppLayout";
import { ChatWorkspace } from "@/components/features/chat/ChatWorkspace";
import { ContextPanel } from "@/components/features/chat/ContextPanel";

export default async function ChatPage({ params }: { params: Promise<{ id: string }> }) {
  const resolvedParams = await params;
  return (
    <AppLayout>
      <ChatWorkspace conversationId={resolvedParams.id} />
    </AppLayout>
  );
}
