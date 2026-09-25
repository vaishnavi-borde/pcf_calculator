"use client";

import { useState } from "react";
import { Upload, FileText, Database, ShieldAlert, CheckCircle2, Search, BrainCircuit } from "lucide-react";

export default function AdminDashboard() {
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [status, setStatus] = useState("");

  const handleUpload = (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;

    setUploading(true);
    setStatus("Running OCR & Extracting Metadata...");

    // Mock upload delay
    setTimeout(() => {
      setStatus("Chunking & Embedding via Gemini...");
      
      setTimeout(() => {
        setStatus("Injecting into Knowledge Graph (Neo4j) and ChromaDB Vector Store...");
        
        setTimeout(() => {
          setUploading(false);
          setStatus("Successfully added to Enterprise Knowledge Base.");
          setFile(null);
        }, 1500);
      }, 1500);
    }, 1500);
  };

  return (
    <div className="flex-1 p-8 overflow-y-auto w-full max-w-6xl mx-auto">
      <h1 className="text-2xl font-bold text-foreground mb-8">Enterprise Admin Dashboard</h1>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
        <div className="bg-card border border-border rounded-xl p-6 shadow-sm">
          <div className="flex items-center gap-4 mb-4">
            <div className="p-3 bg-primary/10 text-primary rounded-lg">
              <Database size={24} />
            </div>
            <div>
              <h3 className="font-semibold text-foreground">Knowledge Base</h3>
              <p className="text-sm text-accent-foreground">42,501 Embeddings</p>
            </div>
          </div>
        </div>

        <div className="bg-card border border-border rounded-xl p-6 shadow-sm">
          <div className="flex items-center gap-4 mb-4">
            <div className="p-3 bg-secondary text-foreground border border-border rounded-lg">
              <BrainCircuit size={24} />
            </div>
            <div>
              <h3 className="font-semibold text-foreground">Active Agents</h3>
              <p className="text-sm text-accent-foreground">10 / 10 Online</p>
            </div>
          </div>
        </div>

        <div className="bg-card border border-border rounded-xl p-6 shadow-sm">
          <div className="flex items-center gap-4 mb-4">
            <div className="p-3 bg-destructive/10 text-destructive rounded-lg">
              <ShieldAlert size={24} />
            </div>
            <div>
              <h3 className="font-semibold text-foreground">Validation Alerts</h3>
              <p className="text-sm text-accent-foreground">3 Data Anomalies Blocked</p>
            </div>
          </div>
        </div>
      </div>

      <div className="bg-card border border-border rounded-xl p-8 shadow-sm max-w-2xl">
        <h2 className="text-xl font-semibold text-foreground mb-2">Ingest New Knowledge</h2>
        <p className="text-sm text-accent-foreground mb-6">Upload ISO Standards, GHG Protocols, or peer-reviewed LCA research papers. The system will automatically parse, extract metadata, and link entities in the Knowledge Graph.</p>
        
        <form onSubmit={handleUpload} className="space-y-4">
          <div className="flex items-center justify-center w-full">
            <label htmlFor="dropzone-file" className="flex flex-col items-center justify-center w-full h-48 border-2 border-border border-dashed rounded-xl cursor-pointer bg-secondary/30 hover:bg-secondary/50 transition-colors">
              <div className="flex flex-col items-center justify-center pt-5 pb-6">
                <Upload className="w-8 h-8 mb-4 text-accent-foreground" />
                <p className="mb-2 text-sm text-accent-foreground">
                  <span className="font-semibold">Click to upload</span> or drag and drop
                </p>
                <p className="text-xs text-accent-foreground/70">PDF (Max 50MB)</p>
              </div>
              <input 
                id="dropzone-file" 
                type="file" 
                className="hidden" 
                accept=".pdf"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
              />
            </label>
          </div>
          
          {file && (
            <div className="flex items-center gap-3 p-3 bg-secondary border border-border rounded-lg">
              <FileText className="text-primary" size={20} />
              <span className="text-sm font-medium text-foreground">{file.name}</span>
            </div>
          )}

          <button
            type="submit"
            disabled={!file || uploading}
            className="w-full flex justify-center py-2.5 px-4 border border-transparent rounded-lg shadow-sm text-sm font-medium text-primary-foreground bg-primary hover:bg-primary/90 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-primary focus:ring-offset-background disabled:opacity-50 transition-colors"
          >
            {uploading ? 'Processing...' : 'Run Pipeline & Ingest'}
          </button>
        </form>

        {status && (
          <div className={`mt-6 p-4 rounded-lg border flex items-start gap-3 ${uploading ? 'bg-secondary border-border' : 'bg-primary/10 border-primary/20'}`}>
            {uploading ? (
               <div className="animate-spin mt-0.5 rounded-full h-4 w-4 border-2 border-primary border-t-transparent" />
            ) : (
               <CheckCircle2 className="text-primary mt-0.5" size={18} />
            )}
            <p className={`text-sm ${uploading ? 'text-accent-foreground' : 'text-primary font-medium'}`}>
              {status}
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
