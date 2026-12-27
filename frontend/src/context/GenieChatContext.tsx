import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { api } from '../services/api';
import { ChatMessage, ConversationSummary, ToolTraceEntry } from '../types';
import { useAuth } from './AuthContext';
import { useCart } from './CartContext';
import { useToast } from './ToastContext';

export type ChatWidgetMode = 'minimized' | 'expanded' | 'maximized';

interface AgentStatus {
  configured: boolean;
  model: string;
  mcp_endpoint: string;
}

interface GenieChatContextValue {
  agentStatus: AgentStatus | null;
  conversations: ConversationSummary[];
  activeConvId: string | null;
  messages: ChatMessage[];
  input: string;
  setInput: (v: string) => void;
  sending: boolean;
  streamingText: string;
  liveTrace: ToolTraceEntry[];
  errorBanner: string | null;
  setErrorBanner: (v: string | null) => void;
  lastFailedMessage: string | null;
  retryLastMessage: () => Promise<boolean>;
  widgetMode: ChatWidgetMode;
  setWidgetMode: (m: ChatWidgetMode) => void;
  openCompact: () => void;
  maximize: () => void;
  minimize: () => void;
  sendMessage: (textOverride?: string) => Promise<boolean>;
  loadConversation: (id: string) => Promise<void>;
  startNewChat: () => void;
  deleteConversation: (id: string) => Promise<void>;
}

const GenieChatContext = createContext<GenieChatContextValue>({} as GenieChatContextValue);

export const SUGGESTED_PROMPTS = [
  'Spicy vegetarian under ₹300',
  'Jain-friendly dinner',
  'Healthy food under ₹250',
  'Chicken biryani for two',
  'No peanuts, fast delivery',
  'Something sweet under ₹150',
];

export const GenieChatProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user } = useAuth();
  const { setCart } = useCart();
  const { toast } = useToast();

  const [agentStatus, setAgentStatus] = useState<AgentStatus | null>(null);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [streamingText, setStreamingText] = useState('');
  const [liveTrace, setLiveTrace] = useState<ToolTraceEntry[]>([]);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);
  const [lastFailedMessage, setLastFailedMessage] = useState<string | null>(null);

  // Synchronous guard to prevent rapid double-click / double-Enter duplicate submissions
  const inFlightRef = useRef(false);

  // Always default to minimized on page load (never auto-open a large panel)
  const [widgetMode, setWidgetMode] = useState<ChatWidgetMode>('minimized');

  useEffect(() => {
    api.agentStatus().then(setAgentStatus).catch(() => {});
  }, []);

  useEffect(() => {
    if (!user) {
      setConversations([]);
      setActiveConvId(null);
      setMessages([]);
      setStreamingText('');
      setLiveTrace([]);
      setErrorBanner(null);
      setLastFailedMessage(null);
      return;
    }
    api
      .listConversations()
      .then((res) => setConversations(res.conversations))
      .catch(() => {});
  }, [user]);

  const loadConversation = useCallback(
    async (id: string) => {
      try {
        const conv = await api.getConversation(id);
        setActiveConvId(conv.id);
        setMessages(conv.messages);
        setStreamingText('');
        setErrorBanner(null);
        setLastFailedMessage(null);
      } catch (err: any) {
        toast(err?.message || 'Could not load conversation', 'error');
      }
    },
    [toast]
  );

  const startNewChat = useCallback(() => {
    setActiveConvId(null);
    setMessages([]);
    setStreamingText('');
    setLiveTrace([]);
    setErrorBanner(null);
    setLastFailedMessage(null);
  }, []);

  const deleteConversation = useCallback(
    async (id: string) => {
      try {
        await api.deleteConversation(id);
        setConversations((prev) => prev.filter((c) => c.id !== id));
        if (activeConvId === id) {
          setActiveConvId(null);
          setMessages([]);
          setStreamingText('');
          setLiveTrace([]);
          setErrorBanner(null);
          setLastFailedMessage(null);
        }
      } catch (err: any) {
        toast(err?.message || 'Could not delete chat', 'error');
      }
    },
    [activeConvId, toast]
  );

  const sendMessage = useCallback(
    async (textOverride?: string): Promise<boolean> => {
      const fromInput = textOverride === undefined;
      const text = (textOverride ?? input).trim();
      if (!text || sending || inFlightRef.current) return false;
      if (!user) {
        toast('Please sign in to chat with Twiggy Genie.', 'info');
        return false;
      }

      inFlightRef.current = true;
      setSending(true);
      setStreamingText('');
      setErrorBanner(null);
      setLastFailedMessage(null);
      setLiveTrace([]);

      const tempUserId = `local-${Date.now()}`;
      const tempUserMsg: ChatMessage = {
        id: tempUserId,
        role: 'user',
        content: text,
        created_at: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, tempUserMsg]);

      let cid = activeConvId;
      let receivedAssistant = false;
      let receivedError = false;
      let inputCleared = false;

      try {
        await api.streamAgentChat(text, cid, (evt, data) => {
          if (evt === 'conversation') {
            cid = data.conversation_id;
            setActiveConvId(data.conversation_id);
            if (fromInput && !inputCleared) {
              setInput('');
              inputCleared = true;
            }
          } else if (evt === 'tool_call') {
            setLiveTrace((prev) => [...prev, { tool: data.name, args: data.args || {}, ok: true, duration_ms: 0 }]);
          } else if (evt === 'tool_result') {
            setLiveTrace((prev) => {
              const copy = [...prev];
              if (copy.length > 0) copy[copy.length - 1] = data;
              else copy.push(data);
              return copy;
            });
          } else if (evt === 'assistant_delta') {
            const chunk = typeof data?.delta === 'string' ? data.delta : '';
            if (chunk) {
              setStreamingText((prev) => prev + chunk);
            }
          } else if (evt === 'cart_update') {
            setCart(data);
          } else if (evt === 'error') {
            receivedError = true;
            const msg = data?.message || "Genie couldn't respond right now. Please try again.";
            setErrorBanner(msg);
            setLastFailedMessage(text);
            setStreamingText('');
            toast(msg, 'error');
          } else if (evt === 'assistant') {
            receivedAssistant = true;
            if (fromInput && !inputCleared) {
              setInput('');
              inputCleared = true;
            }
            setStreamingText('');
            setMessages((prev) => [
              ...prev,
              {
                id: `asst-${Date.now()}`,
                role: 'assistant',
                content: data.text,
                tool_trace: data.tool_trace || [],
                metadata: {
                  recommended_dishes: data.recommended_dishes || [],
                  preview: data.preview || null,
                  order: data.order || null,
                  metrics: data.metrics,
                },
                created_at: new Date().toISOString(),
              },
            ]);
            if (data.cart) setCart(data.cart);
            setLiveTrace([]);
          }
        });

        // Never allow silent failure if the SSE stream ended without either assistant or error
        if (!receivedAssistant && !receivedError) {
          const fallbackMsg = "Genie couldn't respond right now. Please try again.";
          setErrorBanner(fallbackMsg);
          setLastFailedMessage(text);
          setStreamingText('');
          if (fromInput && !inputCleared) {
            setInput(text);
          }
          toast(fallbackMsg, 'error');
          return false;
        }

        if (receivedError) {
          if (fromInput && !inputCleared) {
            setInput(text);
          }
          return false;
        }

        api
          .listConversations()
          .then((res) => setConversations(res.conversations))
          .catch(() => {});
        return true;
      } catch (err: any) {
        const msg = err?.message || "Genie couldn't respond right now. Please try again.";
        setErrorBanner(msg);
        setLastFailedMessage(text);
        setStreamingText('');
        // Restore input text if submission failed before the backend accepted it
        if (fromInput && !inputCleared) {
          setInput(text);
        }
        toast(msg, 'error');
        return false;
      } finally {
        inFlightRef.current = false;
        setSending(false);
      }
    },
    [activeConvId, input, sending, setCart, toast, user]
  );

  const retryLastMessage = useCallback(async (): Promise<boolean> => {
    if (!lastFailedMessage) return false;
    return sendMessage(lastFailedMessage);
  }, [lastFailedMessage, sendMessage]);

  return (
    <GenieChatContext.Provider
      value={{
        agentStatus,
        conversations,
        activeConvId,
        messages,
        input,
        setInput,
        sending,
        streamingText,
        liveTrace,
        errorBanner,
        setErrorBanner,
        lastFailedMessage,
        retryLastMessage,
        widgetMode,
        setWidgetMode,
        openCompact: () => setWidgetMode('expanded'),
        maximize: () => setWidgetMode('maximized'),
        minimize: () => setWidgetMode('minimized'),
        sendMessage,
        loadConversation,
        startNewChat,
        deleteConversation,
      }}
    >
      {children}
    </GenieChatContext.Provider>
  );
};

export const useGenieChat = () => useContext(GenieChatContext);
