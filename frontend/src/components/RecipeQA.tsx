import { useState, useEffect, useRef } from "react";
import {
  MessageCircle,
  Send,
  Loader2,
  Bot,
  CheckCircle,
  X,
  ChefHat,
  Scale,
  ArrowRightLeft,
  Info,
} from "lucide-react";
import { useRecipeQA } from "@/hooks/useAI";
import { useWSStore } from "@/store/websocketStore";
import { useQueryClient } from "@tanstack/react-query";
import api from "@/api/client";
import toast from "react-hot-toast";

interface Props {
  recipeId: string;
}

interface Ingredient {
  name: string;
  quantity: string;
  unit: string;
}

interface Message {
  role: "user" | "assistant";
  text: string;
  action?: string | null;
  updates?: Record<string, unknown> | null;
  applied?: boolean;
}

/** Render basic markdown: **bold**, newlines → <br> */
function MessageText({ text }: { text: string }) {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return (
    <span>
      {parts.map((part, i) => {
        if (part.startsWith("**") && part.endsWith("**")) {
          return <strong key={i}>{part.slice(2, -2)}</strong>;
        }
        return part.split("\n").map((line, j, arr) => (
          <span key={`${i}-${j}`}>
            {line}
            {j < arr.length - 1 && <br />}
          </span>
        ));
      })}
    </span>
  );
}

/** Compact preview of what will change if user clicks Apply */
function ChangesPreview({ updates }: { updates: Record<string, unknown> }) {
  const keys = Object.keys(updates);
  const hasIngredients = keys.includes("ingredients");
  const hasServings = keys.includes("servings");
  const otherFields = keys.filter((k) => k !== "ingredients" && k !== "servings");

  return (
    <div className="mt-1.5 max-w-[88%] rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
      <div className="mb-1 flex items-center gap-1 font-semibold text-amber-900">
        <Info className="h-3 w-3" />
        Proposed changes:
      </div>
      <ul className="space-y-0.5 pl-3.5">
        {hasServings && (
          <li className="flex items-center gap-1">
            <Scale className="h-3 w-3 text-amber-600" />
            Servings → {String(updates.servings)}
          </li>
        )}
        {hasIngredients && (
          <li className="flex items-center gap-1">
            <ArrowRightLeft className="h-3 w-3 text-amber-600" />
            {(updates.ingredients as Ingredient[]).length} ingredient(s) updated
          </li>
        )}
        {otherFields.map((field) => (
          <li key={field} className="flex items-center gap-1">
            <ChefHat className="h-3 w-3 text-amber-600" />
            {field.replace(/_/g, " ")} → {String(updates[field])}
          </li>
        ))}
      </ul>
    </div>
  );
}

const QUICK_PROMPTS = [
  { label: "Scale for 1", prompt: "Scale this recipe for 1 person" },
  { label: "Substitutions", prompt: "What ingredient substitutions can I make?" },
  { label: "Tips", prompt: "Any tips to make this recipe better?" },
];

export default function RecipeQA({ recipeId }: Props) {
  const [open, setOpen] = useState(false);
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [waiting, setWaiting] = useState(false);
  const [applying, setApplying] = useState(false);
  const { mutate, isPending } = useRecipeQA(recipeId);
  const lastEvent = useWSStore((s) => s.lastEvent);
  // Track waiting via ref so the effect doesn't re-run when waiting state changes
  const isWaitingRef = useRef(false);
  const processedEventKey = useRef<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const queryClient = useQueryClient();

  // Auto-scroll to bottom when messages change
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, waiting]);

  // Process incoming WebSocket events.
  useEffect(() => {
    if (!lastEvent || lastEvent.event !== "ai_job_complete") return;
    if (!isWaitingRef.current) return;

    const eventKey = `${lastEvent.timestamp}`;
    if (processedEventKey.current === eventKey) return;
    processedEventKey.current = eventKey;
    isWaitingRef.current = false;

    const payload = lastEvent.payload;

    if (payload?.error) {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", text: `Sorry, something went wrong: ${payload.error}` },
      ]);
      setWaiting(false);
      return;
    }

    if (payload?.result) {
      const result = payload.result as Record<string, unknown>;
      if (result.recipe_id === recipeId) {
        setMessages((prev) => [
          ...prev,
          {
            role: "assistant",
            text: (result.answer as string) || "Done!",
            action: (result.action as string) || null,
            updates: (result.updates as Record<string, unknown>) || null,
          },
        ]);
        setWaiting(false);
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lastEvent, recipeId]);

  const submitQuestion = (q: string) => {
    if (!q.trim() || isPending || isWaitingRef.current) return;
    setMessages((prev) => [...prev, { role: "user", text: q.trim() }]);
    setQuestion("");
    isWaitingRef.current = true;
    setWaiting(true);
    mutate(q.trim());
  };

  const handleSend = () => submitQuestion(question);

  const handleApply = async (msgIndex: number, updates: Record<string, unknown>) => {
    setApplying(true);
    try {
      await api.put(`/recipes/${recipeId}`, updates);
      queryClient.invalidateQueries({ queryKey: ["recipe", recipeId] });
      queryClient.invalidateQueries({ queryKey: ["recipes"] });
      queryClient.invalidateQueries({ queryKey: ["nutrition", recipeId] });
      setMessages((prev) =>
        prev.map((m, i) => (i === msgIndex ? { ...m, applied: true } : m))
      );
      toast.success("Recipe updated!");
    } catch {
      toast.error("Failed to apply changes");
    } finally {
      setApplying(false);
    }
  };

  if (!open) {
    return (
      <button
        onClick={() => setOpen(true)}
        className="fixed bottom-6 right-6 flex items-center gap-2 rounded-full bg-orange-500 px-4 py-3 text-sm font-medium text-white shadow-lg transition-all hover:scale-105 hover:bg-orange-600 hover:shadow-xl"
      >
        <Bot className="h-5 w-5" />
        Ask the AI chef
      </button>
    );
  }

  return (
    <div className="fixed bottom-6 right-6 flex h-[520px] w-[400px] flex-col rounded-2xl border border-slate-200 bg-white shadow-2xl">
      {/* Header */}
      <div className="flex items-center justify-between rounded-t-2xl bg-gradient-to-r from-orange-500 to-amber-500 px-4 py-3">
        <div className="flex items-center gap-2">
          <Bot className="h-5 w-5 text-white" />
          <span className="text-sm font-semibold text-white">AI Chef Assistant</span>
        </div>
        <button
          onClick={() => setOpen(false)}
          className="rounded-full p-1 text-white/80 transition-colors hover:bg-white/20 hover:text-white"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Messages */}
      <div className="flex-1 space-y-3 overflow-y-auto px-4 py-3">
        {messages.length === 0 && (
          <div className="flex flex-col items-center justify-center h-full gap-3 text-center">
            <MessageCircle className="h-8 w-8 text-orange-200" />
            <p className="text-sm font-medium text-slate-500">Ask anything about this recipe</p>
            <p className="text-xs text-slate-400">
              Questions, scaling, substitutions, or cooking tips
            </p>
            {/* Quick prompts */}
            <div className="flex flex-wrap justify-center gap-1.5 pt-1">
              {QUICK_PROMPTS.map((qp) => (
                <button
                  key={qp.label}
                  onClick={() => submitQuestion(qp.prompt)}
                  disabled={waiting || isPending}
                  className="rounded-full border border-orange-200 bg-orange-50 px-3 py-1 text-xs font-medium text-orange-600 transition-colors hover:bg-orange-100 disabled:opacity-50"
                >
                  {qp.label}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg, i) => (
          <div
            key={i}
            className={`flex flex-col ${msg.role === "user" ? "items-end" : "items-start"}`}
          >
            <div
              className={`max-w-[88%] rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed ${
                msg.role === "user"
                  ? "rounded-br-sm bg-orange-500 text-white"
                  : "rounded-bl-sm bg-slate-100 text-slate-800"
              }`}
            >
              <MessageText text={msg.text} />
            </div>

            {/* Changes preview + Apply/Dismiss for action responses */}
            {msg.role === "assistant" &&
              msg.action === "update_recipe" &&
              msg.updates &&
              !msg.applied && (
                <>
                  <ChangesPreview updates={msg.updates} />
                  <div className="mt-1.5 flex gap-2">
                    <button
                      onClick={() => handleApply(i, msg.updates!)}
                      disabled={applying}
                      className="flex items-center gap-1.5 rounded-lg bg-green-50 px-3 py-1.5 text-xs font-medium text-green-700 transition-colors hover:bg-green-100 disabled:opacity-60"
                    >
                      {applying ? (
                        <Loader2 className="h-3 w-3 animate-spin" />
                      ) : (
                        <CheckCircle className="h-3 w-3" />
                      )}
                      Apply changes
                    </button>
                    <button
                      onClick={() =>
                        setMessages((prev) =>
                          prev.map((m, idx) =>
                            idx === i ? { ...m, action: null, updates: null } : m
                          )
                        )
                      }
                      disabled={applying}
                      className="flex items-center gap-1 rounded-lg bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-500 transition-colors hover:bg-slate-100"
                    >
                      <X className="h-3 w-3" />
                      Dismiss
                    </button>
                  </div>
                </>
              )}

            {msg.role === "assistant" && msg.applied && (
              <span className="mt-1 flex items-center gap-1 text-xs text-green-600">
                <CheckCircle className="h-3 w-3" /> Applied
              </span>
            )}
          </div>
        ))}

        {waiting && (
          <div className="flex items-start">
            <div className="flex items-center gap-2 rounded-2xl rounded-bl-sm bg-slate-100 px-3.5 py-2.5 text-sm text-slate-500">
              <Loader2 className="h-3.5 w-3.5 animate-spin text-orange-400" />
              Thinking...
            </div>
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="border-t border-slate-100 px-3 py-3">
        <div className="flex items-center gap-2">
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleSend()}
            placeholder="Ask or request a change…"
            maxLength={500}
            disabled={waiting || isPending}
            className="flex-1 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-orange-400 focus:bg-white focus:outline-none disabled:opacity-60"
          />
          <button
            onClick={handleSend}
            disabled={isPending || waiting || !question.trim()}
            className="flex-shrink-0 rounded-xl bg-orange-500 p-2.5 text-white transition-colors hover:bg-orange-600 disabled:opacity-40"
          >
            <Send className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );
}
