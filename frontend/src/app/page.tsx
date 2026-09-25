"use client";

import { useState, useRef, useEffect, Suspense } from "react";
import { Send, User, Bot, Loader2 } from "lucide-react";
import axios from "axios";
import { auth, db } from "@/lib/firebase";
import { useAuthState } from "react-firebase-hooks/auth";
import { useRouter, useSearchParams } from "next/navigation";
import { collection, query, orderBy, onSnapshot, addDoc, serverTimestamp, updateDoc, doc } from "firebase/firestore";

type InteractiveOptions = {
  functional_unit?: string[];
  boundary?: string[];
  data_collection?: {
    type: "primary_data_ask" | "secondary_data_ask" | "process_flow_edit";
    flow?: string[];
  };
};

type Message = {
  id: string;
  role: "user" | "ai";
  content: string;
  interactiveOptions?: InteractiveOptions;
  requiresSelection?: boolean;
};

function ChatInterface() {
  const [user, loadingAuth] = useAuthState(auth);
  const router = useRouter();
  const searchParams = useSearchParams();
  const chatId = searchParams.get("chatId");
  
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loadingMsg, setLoadingMsg] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const [selectedUnit, setSelectedUnit] = useState("");
  const [selectedBoundary, setSelectedBoundary] = useState("");

  useEffect(() => {
    // We no longer force redirect. Guests can chat, but history won't be saved.
  }, [user, loadingAuth, router]);

  useEffect(() => {
    if (!user) {
      setMessages([{
        id: "welcome-guest",
        role: "ai",
        content: "Hello! I am your Enterprise Sustainability Consultant. You can start calculating a carbon footprint right away, or Sign In from the sidebar to save your chat history permanently!"
      }]);
      return;
    }
    
    if (user && !chatId) {
      setMessages([{
        id: "welcome-user",
        role: "ai",
        content: "Welcome back! Select a previous calculation from the sidebar or click 'New Calculation' to begin."
      }]);
      return;
    }

    const q = query(
      collection(db, `conversations/${chatId}/messages`),
      orderBy("timestamp", "asc")
    );

    const unsubscribe = onSnapshot(q, (snapshot) => {
      const msgs = snapshot.docs.map(doc => {
        const data = doc.data();
        return {
          id: doc.id,
          role: data.role,
          content: data.content,
          interactiveOptions: data.interactiveOptions,
          requiresSelection: data.requiresSelection
        } as Message;
      });
      
      if (msgs.length === 0) {
        setMessages([{
          id: "welcome",
          role: "ai",
          content: "Hello! I am your Enterprise Sustainability Consultant. What product's carbon footprint would you like to calculate today?"
        }]);
      } else {
        setMessages(msgs);
      }
    });

    return () => unsubscribe();
  }, [chatId, user]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const saveMessageToFirebase = async (msg: Omit<Message, "id">) => {
    if (!chatId) return;
    await addDoc(collection(db, `conversations/${chatId}/messages`), {
      ...msg,
      timestamp: serverTimestamp()
    });
    await updateDoc(doc(db, "conversations", chatId), {
      updatedAt: serverTimestamp()
    });
  };

  const sendMessageToBackend = async (text: string, options?: any) => {
    setLoadingMsg(true);
    try {
      const payload: any = { message: text, session_id: chatId };
      if (options) {
        Object.assign(payload, options);
      }

      const res = await axios.post("http://localhost:8000/api/chat", payload);
      const data = res.data;

      let parsedContent = data.message;
      let interactiveOptions = undefined;
      let requiresSelection = false;

      try {
        const parsed = JSON.parse(data.message);
        if (parsed.options) {
          parsedContent = parsed.text;
          interactiveOptions = parsed.options;
          requiresSelection = parsed.requires_selection;
        }
      } catch (e) {}

      const aiMsg: Message = {
        id: Date.now().toString(),
        role: "ai",
        content: parsedContent,
        interactiveOptions,
        requiresSelection,
      };
      
      // Update local state for guests or fast feedback
      setMessages((prev) => [...prev, aiMsg]);

      await saveMessageToFirebase(aiMsg);

    } catch (error) {
      console.error(error);
      setMessages((prev) => [...prev, { id: Date.now().toString(), role: "ai", content: "Error connecting to backend." }]);
    } finally {
      setLoadingMsg(false);
    }
  };

  const handleSend = async () => {
    // If logged in, require a chatId. If guest, allow sending without chatId.
    if (!input.trim() || loadingMsg) return;
    if (user && !chatId) return;

    const userText = input;
    setInput("");
    
    // Add to local state immediately so guests see their message
    setMessages((prev) => [...prev, { id: Date.now().toString(), role: "user", content: userText }]);
    
    if (user && chatId) {
      await saveMessageToFirebase({ role: "user", content: userText });
    }
    await sendMessageToBackend(userText);
  };

  const handleSelectionSubmit = async (msgId: string) => {
    if (!selectedUnit || !selectedBoundary) return;
    if (user && !chatId) return;
    
    // Update old message locally
    setMessages(prev => prev.map(m => m.id === msgId ? { ...m, requiresSelection: false } : m));
    
    const userText = `${selectedUnit}, ${selectedBoundary}`;
    setMessages(prev => [...prev, { id: Date.now().toString(), role: "user", content: userText }]);
    
    if (user && chatId) {
      await saveMessageToFirebase({ role: "user", content: userText });
    }
    
    await sendMessageToBackend("", { functional_unit: selectedUnit, system_boundary: selectedBoundary });
  };

  if (loadingAuth) {
    return <div className="h-full flex items-center justify-center"><Loader2 className="animate-spin text-primary" /></div>;
  }

  return (
    <div className="flex flex-col h-full w-full max-w-5xl mx-auto p-4">
      {/* Chat Area */}
      <div className="flex-1 overflow-y-auto mb-4 space-y-6 pr-4 scrollbar-thin">
        {messages.map((msg) => (
          <div key={msg.id} className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
            <div className={`flex gap-4 max-w-[80%] ${msg.role === "user" ? "flex-row-reverse" : "flex-row"}`}>
              <div className={`flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center ${msg.role === "user" ? "bg-accent" : "bg-primary text-primary-foreground"}`}>
                {msg.role === "user" ? <User size={16} /> : <Bot size={16} />}
              </div>
              
              <div className={`flex flex-col ${msg.role === "user" ? "items-end" : "items-start"} w-full`}>
                <div className={`px-4 py-3 rounded-2xl ${
                  msg.role === "user" 
                    ? "bg-accent text-foreground rounded-tr-sm" 
                    : "bg-card border border-border text-card-foreground rounded-tl-sm shadow-sm w-full"
                }`}>
                  <p className="text-sm leading-relaxed whitespace-pre-wrap">{msg.content}</p>
                  
                  {msg.interactiveOptions?.functional_unit && msg.requiresSelection && (
                    <div className="mt-6 space-y-6 border-t border-border pt-4">
                      <div>
                        <h4 className="font-semibold text-foreground mb-3 text-sm">Functional unit</h4>
                        <div className="space-y-2">
                          {msg.interactiveOptions.functional_unit.map((unit, idx) => (
                            <label key={idx} className="flex items-center space-x-3 cursor-pointer">
                              <input 
                                type="radio" name="functional_unit" value={unit}
                                checked={selectedUnit === unit}
                                onChange={(e) => setSelectedUnit(e.target.value)}
                                className="form-radio h-4 w-4 text-primary bg-secondary border-border"
                              />
                              <span className="text-sm">{unit}</span>
                            </label>
                          ))}
                        </div>
                      </div>

                      <div>
                        <h4 className="font-semibold text-foreground mb-3 text-sm">Boundary</h4>
                        <div className="space-y-2">
                          {msg.interactiveOptions.boundary?.map((bnd, idx) => (
                            <label key={idx} className="flex items-center space-x-3 cursor-pointer">
                              <input 
                                type="radio" name="boundary" value={bnd}
                                checked={selectedBoundary === bnd}
                                onChange={(e) => setSelectedBoundary(e.target.value)}
                                className="form-radio h-4 w-4 text-primary bg-secondary border-border"
                              />
                              <span className="text-sm">{bnd}</span>
                            </label>
                          ))}
                        </div>
                      </div>
                      
                      <button
                        onClick={() => handleSelectionSubmit(msg.id)}
                        disabled={!selectedUnit || !selectedBoundary}
                        className="mt-4 w-full py-2 bg-primary text-primary-foreground text-sm rounded-lg disabled:opacity-50"
                      >
                        Submit Selection
                      </button>
                    </div>
                  )}

                  {msg.interactiveOptions?.data_collection && msg.requiresSelection && (
                    <div className="mt-6 space-y-4 border-t border-border pt-4">
                      {msg.interactiveOptions.data_collection.type === "process_flow_edit" && (
                        <div className="space-y-4">
                          <div className="p-4 bg-background rounded-lg border border-border font-mono text-sm space-y-2">
                            {msg.interactiveOptions.data_collection.flow?.map((step, idx) => (
                              <div key={idx} className="flex flex-col items-center">
                                <div className="text-primary">{step}</div>
                                {idx < msg.interactiveOptions!.data_collection!.flow!.length - 1 && (
                                  <div className="text-accent-foreground text-xs">↓</div>
                                )}
                              </div>
                            ))}
                          </div>
                          <button
                            onClick={async () => {
                              setMessages(prev => prev.map(m => m.id === msg.id ? { ...m, requiresSelection: false } : m));
                              const text = "Looks good. Proceed.";
                              await saveMessageToFirebase({ role: "user", content: text });
                              await sendMessageToBackend("", { process_flow_confirmed: true });
                            }}
                            className="w-full py-2 bg-primary text-primary-foreground text-sm rounded-lg"
                          >
                            Confirm Flow
                          </button>
                        </div>
                      )}
                      
                      {msg.interactiveOptions.data_collection.type === "primary_data_ask" && (
                        <div className="flex gap-4">
                          <button
                            onClick={async () => {
                              setMessages(prev => prev.map(m => m.id === msg.id ? { ...m, requiresSelection: false } : m));
                              await saveMessageToFirebase({ role: "user", content: "Yes, I have actual data." });
                              await sendMessageToBackend("Yes, I have actual data.", { has_primary_data: true });
                            }}
                            className="flex-1 py-2 bg-primary text-primary-foreground text-sm rounded-lg"
                          >
                            Yes, I have actual data
                          </button>
                          <button
                            onClick={async () => {
                              setMessages(prev => prev.map(m => m.id === msg.id ? { ...m, requiresSelection: false } : m));
                              await saveMessageToFirebase({ role: "user", content: "No, use secondary data." });
                              await sendMessageToBackend("No, use secondary data.", { has_primary_data: false });
                            }}
                            className="flex-1 py-2 bg-secondary text-foreground text-sm rounded-lg border border-border"
                          >
                            No
                          </button>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>
        ))}
        {loadingMsg && (
          <div className="flex justify-start">
             <div className="flex gap-4 max-w-[80%] flex-row">
                <div className="flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center bg-primary text-primary-foreground">
                  <Bot size={16} />
                </div>
                <div className="px-4 py-3 rounded-2xl bg-card border border-border text-card-foreground rounded-tl-sm shadow-sm flex items-center gap-2">
                  <Loader2 size={16} className="animate-spin text-primary" />
                  <span className="text-sm">Agent is thinking...</span>
                </div>
             </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      <div className="relative">
        <textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); handleSend(); }
          }}
          placeholder={(user && !chatId) ? "Select or create a chat first..." : "e.g. I want to calculate PCF for a cotton T-shirt..."}
          className="w-full resize-none rounded-xl border border-border bg-card p-4 pr-12 text-sm text-foreground focus:ring-1 focus:ring-primary min-h-[60px]"
          rows={2}
          disabled={loadingMsg || (!!user && !chatId)}
        />
        <button
          onClick={handleSend}
          className="absolute right-3 bottom-3 p-2 rounded-lg bg-primary text-primary-foreground hover:bg-primary/90 disabled:opacity-50"
          disabled={!input.trim() || loadingMsg || (!!user && !chatId)}
        >
          <Send size={18} />
        </button>
      </div>
    </div>
  );
}

export default function Home() {
  return (
    <Suspense fallback={<div>Loading...</div>}>
      <ChatInterface />
    </Suspense>
  );
}
