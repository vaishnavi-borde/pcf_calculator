"use client";

import { useState, useEffect } from "react";
import { Plus, MessageSquare, MoreVertical, Trash2, Edit2, LogOut } from "lucide-react";
import { auth, db } from "@/lib/firebase";
import { useAuthState } from "react-firebase-hooks/auth";
import { collection, query, where, orderBy, onSnapshot, addDoc, serverTimestamp, deleteDoc, doc, updateDoc } from "firebase/firestore";
import { useRouter, usePathname } from "next/navigation";
import { signOut } from "firebase/auth";
import Link from "next/link";

export default function Sidebar() {
  const [user, loading] = useAuthState(auth);
  const [conversations, setConversations] = useState<any[]>([]);
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (!user) return;

    const q = query(
      collection(db, "conversations"),
      where("userId", "==", user.uid)
    );

    const unsubscribe = onSnapshot(q, (snapshot) => {
      const convos = snapshot.docs.map(doc => ({
        id: doc.id,
        ...doc.data()
      })).sort((a: any, b: any) => {
        const timeA = a.updatedAt?.toMillis() || 0;
        const timeB = b.updatedAt?.toMillis() || 0;
        return timeB - timeA;
      });
      setConversations(convos);
    });

    return () => unsubscribe();
  }, [user]);

  const createNewChat = async () => {
    if (!user) return router.push("/login");

    try {
      const docRef = await addDoc(collection(db, "conversations"), {
        userId: user.uid,
        title: "New Calculation",
        createdAt: serverTimestamp(),
        updatedAt: serverTimestamp()
      });

      router.push(`/?chatId=${docRef.id}`);
    } catch (error: any) {
      console.error("Error creating chat:", error);
      alert(`Failed to create chat. Did you enable Firestore Database in the Firebase Console? Error: ${error.message}`);
    }
  };

  const deleteChat = async (id: string) => {
    await deleteDoc(doc(db, "conversations", id));
  };

  const renameChat = async (id: string, currentTitle: string) => {
    const newTitle = prompt("Enter new title:", currentTitle);
    if (newTitle && newTitle.trim()) {
      await updateDoc(doc(db, "conversations", id), {
        title: newTitle.trim()
      });
    }
  };

  const handleLogout = async () => {
    await signOut(auth);
    router.push("/login");
  };

  // Don't show sidebar on auth pages
  if (pathname === "/login" || pathname === "/signup") return null;

  return (
    <aside className="w-64 border-r border-border bg-secondary flex-shrink-0 flex flex-col h-screen">
      <div className="p-4 border-b border-border">
        <h1 className="text-lg font-bold text-primary tracking-tight">PCF AI Consultant</h1>
        <p className="text-xs text-accent-foreground mt-1">Enterprise Edition</p>
      </div>

      <div className="p-4">
        <button 
          onClick={createNewChat}
          className="w-full flex items-center gap-3 px-4 py-2.5 bg-primary/10 text-primary hover:bg-primary/20 rounded-xl transition-colors font-medium border border-primary/20"
        >
          <Plus size={18} />
          New Calculation
        </button>
      </div>

      <div className="flex-1 overflow-y-auto px-2 space-y-1 scrollbar-thin">
        {loading ? (
          <p className="text-sm text-accent-foreground px-4 py-2">Loading chats...</p>
        ) : conversations.length === 0 ? (
          <p className="text-sm text-accent-foreground px-4 py-2">No previous chats.</p>
        ) : (
          conversations.map((chat) => (
            <div key={chat.id} className="group relative flex items-center rounded-lg hover:bg-accent transition-colors">
              <Link 
                href={`/?chatId=${chat.id}`}
                className="flex-1 flex items-center gap-3 px-3 py-2.5 text-sm text-foreground overflow-hidden"
              >
                <MessageSquare size={16} className="text-accent-foreground shrink-0" />
                <span className="truncate">{chat.title}</span>
              </Link>
              
              <div className="absolute right-2 opacity-0 group-hover:opacity-100 flex items-center gap-1 bg-accent pl-2">
                <button onClick={() => renameChat(chat.id, chat.title)} className="p-1 hover:text-primary text-accent-foreground rounded">
                  <Edit2 size={14} />
                </button>
                <button onClick={() => deleteChat(chat.id)} className="p-1 hover:text-destructive text-accent-foreground rounded">
                  <Trash2 size={14} />
                </button>
              </div>
            </div>
          ))
        )}
      </div>

      <div className="p-4 border-t border-border space-y-2">
        <Link href="/admin" className="block px-3 py-2 rounded-md text-accent-foreground hover:bg-accent hover:text-foreground text-sm font-medium transition-colors">
          Admin Settings
        </Link>
        {user ? (
          <div className="flex items-center justify-between px-3 py-2 mt-2 pt-2 border-t border-border">
            <span className="text-sm text-foreground truncate max-w-[140px]">{user.email}</span>
            <button onClick={handleLogout} className="p-1.5 text-accent-foreground hover:text-destructive rounded-md transition-colors">
              <LogOut size={16} />
            </button>
          </div>
        ) : (
          <Link href="/login" className="block px-3 py-2 rounded-md text-accent-foreground hover:bg-accent hover:text-foreground text-sm font-medium transition-colors">
            Sign In
          </Link>
        )}
      </div>
    </aside>
  );
}
