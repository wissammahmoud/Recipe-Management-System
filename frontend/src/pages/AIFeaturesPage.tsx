import { useState, useCallback, useRef, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import {
  Sparkles,
  FileText,
  Image,
  Link,
  Loader2,
  ArrowRight,
} from "lucide-react";
import {
  useGenerateRecipe,
  useParseText,
  useImageToRecipe,
  useImportFromUrl,
} from "@/hooks/useAI";
import { useWSStore } from "@/store/websocketStore";

type Tab = "generate" | "parse" | "image" | "url";

/* ------------------------------------------------------------------ */
/*  Cooking Loading Animation                                           */
/* ------------------------------------------------------------------ */

const COOKING_MESSAGES = [
  "Gathering fresh ingredients...",
  "Preheating the AI oven...",
  "Chopping and dicing...",
  "Mixing the flavors together...",
  "Simmering to perfection...",
  "Tasting and adjusting seasoning...",
  "Plating the final recipe...",
];

const COOKING_EMOJIS = ["🥘", "🍳", "🫕", "🥄", "👨‍🍳", "🌶️", "🧄", "🫙", "🍲"];

function CookingLoader({ label }: { label: string }) {
  const [msgIdx, setMsgIdx] = useState(0);
  const [emojiIdx, setEmojiIdx] = useState(0);

  useEffect(() => {
    const interval = setInterval(() => {
      setMsgIdx((prev) => (prev + 1) % COOKING_MESSAGES.length);
      setEmojiIdx((prev) => (prev + 1) % COOKING_EMOJIS.length);
    }, 2200);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="flex flex-col items-center justify-center py-14 gap-5">
      {/* Bouncing emoji */}
      <div
        className="text-6xl select-none"
        style={{ animation: "cookBounce 0.8s ease-in-out infinite alternate" }}
      >
        {COOKING_EMOJIS[emojiIdx]}
      </div>

      {/* Steam bubbles */}
      <div className="flex items-end gap-1.5 h-5">
        {[0, 1, 2, 3].map((i) => (
          <div
            key={i}
            className="rounded-full bg-orange-300 opacity-70"
            style={{
              width: 6 + i * 2,
              height: 6 + i * 2,
              animation: `steamPop 1.2s ease-in-out ${i * 0.25}s infinite`,
            }}
          />
        ))}
      </div>

      {/* Label */}
      <p className="text-base font-semibold text-orange-600">{label}</p>

      {/* Cycling message */}
      <p
        key={msgIdx}
        className="text-sm text-slate-600 animate-in fade-in duration-500"
      >
        {COOKING_MESSAGES[msgIdx]}
      </p>

      <p className="text-xs text-slate-400">This may take up to a minute</p>

      {/* CSS keyframes injected inline once */}
      <style>{`
        @keyframes cookBounce {
          from { transform: translateY(0) rotate(-5deg); }
          to   { transform: translateY(-12px) rotate(5deg); }
        }
        @keyframes steamPop {
          0%, 100% { transform: translateY(0); opacity: 0.7; }
          50%       { transform: translateY(-8px); opacity: 0.3; }
        }
      `}</style>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Page Shell                                                          */
/* ------------------------------------------------------------------ */

export default function AIFeaturesPage() {
  const [activeTab, setActiveTab] = useState<Tab>("generate");

  const tabs: { id: Tab; label: string; icon: React.ReactNode }[] = [
    { id: "generate", label: "Generate", icon: <Sparkles className="h-4 w-4" /> },
    { id: "parse", label: "Parse Text", icon: <FileText className="h-4 w-4" /> },
    { id: "image", label: "From Image", icon: <Image className="h-4 w-4" /> },
    { id: "url", label: "From URL", icon: <Link className="h-4 w-4" /> },
  ];

  return (
    <div className="mx-auto max-w-3xl px-4 py-8">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-slate-900">AI Recipe Tools</h1>
        <p className="mt-1 text-sm text-slate-500">
          Generate, parse, or import recipes using AI
        </p>
      </div>

      {/* Tabs */}
      <div className="mb-6 flex gap-1 rounded-lg bg-slate-100 p-1">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`flex flex-1 items-center justify-center gap-2 rounded-md px-3 py-2 text-sm font-medium transition-colors ${
              activeTab === tab.id
                ? "bg-white text-orange-600 shadow-sm"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            {tab.icon}
            <span className="hidden sm:inline">{tab.label}</span>
          </button>
        ))}
      </div>

      {/* Tab content */}
      {activeTab === "generate" && <GeneratePanel />}
      {activeTab === "parse" && <ParsePanel />}
      {activeTab === "image" && <ImagePanel />}
      {activeTab === "url" && <URLPanel />}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Generate Recipe Panel                                              */
/* ------------------------------------------------------------------ */

function GeneratePanel() {
  const [prompt, setPrompt] = useState("");
  const [isProcessing, setIsProcessing] = useState(false);
  const [jobError, setJobError] = useState<string | null>(null);
  const { mutate, isPending } = useGenerateRecipe();
  const navigate = useNavigate();
  const lastEvent = useWSStore((s) => s.lastEvent);
  const pendingJobRef = useRef<string | null>(null);

  useEffect(() => {
    if (lastEvent?.event === "ai_job_complete" && pendingJobRef.current) {
      pendingJobRef.current = null;
      setIsProcessing(false);
      if (lastEvent.payload?.error) {
        setJobError(String(lastEvent.payload.error));
      } else if ((lastEvent.payload?.result as Record<string, unknown>)?.id) {
        navigate(`/recipes/${(lastEvent.payload.result as Record<string, unknown>).id}`);
      }
    }
  }, [lastEvent, navigate]);

  if (isProcessing || isPending) {
    return (
      <div className="rounded-xl border border-orange-100 bg-white p-6">
        <CookingLoader label="Crafting your recipe..." />
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6">
      <h2 className="mb-2 text-lg font-semibold text-slate-900">
        Generate a Recipe
      </h2>
      <p className="mb-4 text-sm text-slate-500">
        Describe what you'd like to cook and AI will create a full recipe.
      </p>
      <textarea
        value={prompt}
        onChange={(e) => setPrompt(e.target.value)}
        placeholder="e.g., A healthy Mediterranean chicken dish with lemon and herbs..."
        rows={4}
        maxLength={1000}
        className="w-full rounded-lg border border-slate-300 px-4 py-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-orange-500 focus:outline-none focus:ring-1 focus:ring-orange-500"
      />
      {jobError && (
        <div className="mt-3 rounded-lg bg-red-50 border border-red-200 px-4 py-3 text-sm text-red-700">
          {jobError}
          <button onClick={() => setJobError(null)} className="ml-2 underline text-red-500">Dismiss</button>
        </div>
      )}
      <div className="mt-2 flex items-center justify-between">
        <span className="text-xs text-slate-400">
          {prompt.length}/1000 characters
        </span>
        <button
          onClick={() => {
            setJobError(null);
            mutate(prompt, {
              onSuccess: (data) => {
                pendingJobRef.current = data.job_id;
                setIsProcessing(true);
                setPrompt("");
              },
            });
          }}
          disabled={isPending || prompt.length < 3}
          className="flex items-center gap-2 rounded-lg bg-orange-500 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-orange-600 disabled:opacity-50"
        >
          {isPending ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Sparkles className="h-4 w-4" />
          )}
          Generate
        </button>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Parse Text Panel                                                   */
/* ------------------------------------------------------------------ */

function ParsePanel() {
  const [text, setText] = useState("");
  const [isProcessing, setIsProcessing] = useState(false);
  const [jobError, setJobError] = useState<string | null>(null);
  const { mutate, isPending } = useParseText();
  const navigate = useNavigate();
  const lastEvent = useWSStore((s) => s.lastEvent);
  const pendingRef = useRef(false);

  useEffect(() => {
    if (lastEvent?.event === "ai_job_complete" && pendingRef.current) {
      pendingRef.current = false;
      setIsProcessing(false);
      if (lastEvent.payload?.error) {
        setJobError(String(lastEvent.payload.error));
      } else if ((lastEvent.payload?.result as Record<string, unknown>)?.id) {
        navigate(`/recipes/${(lastEvent.payload.result as Record<string, unknown>).id}`);
      }
    }
  }, [lastEvent, navigate]);

  if (isProcessing || isPending) {
    return (
      <div className="rounded-xl border border-orange-100 bg-white p-6">
        <CookingLoader label="Parsing your recipe text..." />
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6">
      <h2 className="mb-2 text-lg font-semibold text-slate-900">
        Parse Recipe Text
      </h2>
      <p className="mb-4 text-sm text-slate-500">
        Paste unstructured recipe text and AI will extract the ingredients and
        steps.
      </p>
      <textarea
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder="Paste your recipe text here..."
        rows={8}
        maxLength={10000}
        className="w-full rounded-lg border border-slate-300 px-4 py-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-orange-500 focus:outline-none focus:ring-1 focus:ring-orange-500"
      />
      {jobError && (
        <div className="mt-3 rounded-lg bg-red-50 border border-red-200 px-4 py-3 text-sm text-red-700">
          {jobError}
          <button onClick={() => setJobError(null)} className="ml-2 underline text-red-500">Dismiss</button>
        </div>
      )}
      <div className="mt-2 flex items-center justify-between">
        <span className="text-xs text-slate-400">
          {text.length}/10000 characters
        </span>
        <button
          onClick={() => {
            setJobError(null);
            mutate(text, {
              onSuccess: () => {
                pendingRef.current = true;
                setIsProcessing(true);
                setText("");
              },
            });
          }}
          disabled={isPending || text.length < 10}
          className="flex items-center gap-2 rounded-lg bg-orange-500 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-orange-600 disabled:opacity-50"
        >
          {isPending ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <FileText className="h-4 w-4" />
          )}
          Parse
        </button>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Image Upload Panel                                                 */
/* ------------------------------------------------------------------ */

function ImagePanel() {
  const [preview, setPreview] = useState<string | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [isProcessing, setIsProcessing] = useState(false);
  const [jobError, setJobError] = useState<string | null>(null);
  const { mutate, isPending } = useImageToRecipe();
  const navigate = useNavigate();
  const lastEvent = useWSStore((s) => s.lastEvent);
  const pendingRef = useRef(false);

  useEffect(() => {
    if (lastEvent?.event === "ai_job_complete" && pendingRef.current) {
      pendingRef.current = false;
      setIsProcessing(false);
      if (lastEvent.payload?.error) {
        setJobError(String(lastEvent.payload.error));
      } else if ((lastEvent.payload?.result as Record<string, unknown>)?.id) {
        navigate(`/recipes/${(lastEvent.payload.result as Record<string, unknown>).id}`);
      }
    }
  }, [lastEvent, navigate]);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    const dropped = e.dataTransfer.files[0];
    if (dropped && dropped.type.startsWith("image/")) {
      setFile(dropped);
      setPreview(URL.createObjectURL(dropped));
    }
  }, []);

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const selected = e.target.files?.[0];
    if (selected) {
      setFile(selected);
      setPreview(URL.createObjectURL(selected));
    }
  };

  if (isProcessing || isPending) {
    return (
      <div className="rounded-xl border border-orange-100 bg-white p-6">
        <CookingLoader label="Analysing your image..." />
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6">
      <h2 className="mb-2 text-lg font-semibold text-slate-900">
        Recipe from Image
      </h2>
      <p className="mb-4 text-sm text-slate-500">
        Upload a photo of a recipe, food, or screenshot — AI will extract the recipe.
      </p>

      <div
        onDrop={handleDrop}
        onDragOver={(e) => e.preventDefault()}
        className="flex min-h-[200px] cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed border-slate-300 bg-slate-50 transition-colors hover:border-orange-400"
        onClick={() => document.getElementById("image-input")?.click()}
      >
        {preview ? (
          <img
            src={preview}
            alt="Preview"
            className="max-h-48 rounded-lg object-contain"
          />
        ) : (
          <>
            <Image className="mb-2 h-8 w-8 text-slate-400" />
            <p className="text-sm text-slate-500">
              Drop an image here or click to browse
            </p>
            <p className="mt-1 text-xs text-slate-400">
              JPEG, PNG, or WebP — max 10 MB
            </p>
          </>
        )}
      </div>
      <input
        id="image-input"
        type="file"
        accept="image/jpeg,image/png,image/webp"
        onChange={handleFileSelect}
        className="hidden"
      />

      {jobError && (
        <div className="mt-3 rounded-lg bg-red-50 border border-red-200 px-4 py-3 text-sm text-red-700">
          {jobError}
          <button onClick={() => setJobError(null)} className="ml-2 underline text-red-500">Dismiss</button>
        </div>
      )}
      {file && (
        <div className="mt-4 flex items-center justify-between">
          <span className="text-sm text-slate-600">{file.name}</span>
          <button
            onClick={() => {
              setJobError(null);
              mutate(file, {
                onSuccess: () => {
                  pendingRef.current = true;
                  setIsProcessing(true);
                },
              });
            }}
            disabled={isPending}
            className="flex items-center gap-2 rounded-lg bg-orange-500 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-orange-600 disabled:opacity-50"
          >
            {isPending ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <ArrowRight className="h-4 w-4" />
            )}
            Extract Recipe
          </button>
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  URL Import Panel                                                   */
/* ------------------------------------------------------------------ */

function URLPanel() {
  const [url, setUrl] = useState("");
  const [isProcessing, setIsProcessing] = useState(false);
  const [jobError, setJobError] = useState<string | null>(null);
  const { mutate, isPending } = useImportFromUrl();
  const navigate = useNavigate();
  const lastEvent = useWSStore((s) => s.lastEvent);
  const pendingRef = useRef(false);

  useEffect(() => {
    if (lastEvent?.event === "ai_job_complete" && pendingRef.current) {
      pendingRef.current = false;
      setIsProcessing(false);
      if (lastEvent.payload?.error) {
        setJobError(String(lastEvent.payload.error));
      } else if ((lastEvent.payload?.result as Record<string, unknown>)?.id) {
        navigate(`/recipes/${(lastEvent.payload.result as Record<string, unknown>).id}`);
      }
    }
  }, [lastEvent, navigate]);

  if (isProcessing || isPending) {
    return (
      <div className="rounded-xl border border-orange-100 bg-white p-6">
        <CookingLoader label="Importing recipe from URL..." />
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6">
      <h2 className="mb-2 text-lg font-semibold text-slate-900">
        Import from URL
      </h2>
      <p className="mb-4 text-sm text-slate-500">
        Paste a recipe URL from any website, Instagram, or TikTok.
      </p>
      <input
        type="url"
        value={url}
        onChange={(e) => setUrl(e.target.value)}
        placeholder="https://example.com/recipe/..."
        className="w-full rounded-lg border border-slate-300 px-4 py-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-orange-500 focus:outline-none focus:ring-1 focus:ring-orange-500"
      />
      {jobError && (
        <div className="mt-3 rounded-lg bg-red-50 border border-red-200 px-4 py-3 text-sm text-red-700">
          {jobError}
          <button onClick={() => setJobError(null)} className="ml-2 underline text-red-500">Dismiss</button>
        </div>
      )}
      <div className="mt-4 flex justify-end">
        <button
          onClick={() => {
            setJobError(null);
            mutate(url, {
              onSuccess: (data) => {
                if (data.existing_recipe_id) {
                  navigate(`/recipes/${data.existing_recipe_id}`);
                } else {
                  pendingRef.current = true;
                  setIsProcessing(true);
                  setUrl("");
                }
              },
            });
          }}
          disabled={isPending || url.length < 10}
          className="flex items-center gap-2 rounded-lg bg-orange-500 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-orange-600 disabled:opacity-50"
        >
          {isPending ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Link className="h-4 w-4" />
          )}
          Import
        </button>
      </div>
    </div>
  );
}
