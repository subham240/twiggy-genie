import { useCallback, useEffect, useRef, useState } from 'react';

interface SpeechRecognitionAlternativeLike {
  transcript: string;
}

interface SpeechRecognitionResultLike {
  isFinal: boolean;
  0: SpeechRecognitionAlternativeLike;
}

interface SpeechRecognitionEventLike {
  resultIndex: number;
  results: ArrayLike<SpeechRecognitionResultLike>;
}

interface SpeechRecognitionLike {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

type SpeechRecognitionCtor = new () => SpeechRecognitionLike;

function getSpeechCtor(): SpeechRecognitionCtor | null {
  if (typeof window === 'undefined') return null;
  const w = window as unknown as {
    SpeechRecognition?: SpeechRecognitionCtor;
    webkitSpeechRecognition?: SpeechRecognitionCtor;
  };
  return w.SpeechRecognition || w.webkitSpeechRecognition || null;
}

export type VoiceLang = 'en-IN' | 'hi-IN';

export function useVoice(options: {
  onTranscript: (text: string, isFinal: boolean) => void;
}) {
  const [listening, setListening] = useState(false);
  const [lang, setLang] = useState<VoiceLang>('en-IN');
  const [autoSpeak, setAutoSpeak] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [voiceError, setVoiceError] = useState<string | null>(null);

  const recRef = useRef<SpeechRecognitionLike | null>(null);
  const onTranscriptRef = useRef(options.onTranscript);
  onTranscriptRef.current = options.onTranscript;

  const sttSupported = getSpeechCtor() !== null;
  const ttsSupported = typeof window !== 'undefined' && 'speechSynthesis' in window;

  const stopListening = useCallback(() => {
    try {
      recRef.current?.stop();
    } catch {
      // ignore already-stopped errors
    }
    recRef.current = null;
    setListening(false);
  }, []);

  const startListening = useCallback(() => {
    setVoiceError(null);
    const Ctor = getSpeechCtor();
    if (!Ctor) {
      setVoiceError('Voice input is supported in Chrome, Edge, and Safari.');
      return;
    }
    stopListening();
    try {
      const rec = new Ctor();
      rec.lang = lang;
      rec.continuous = false;
      rec.interimResults = true;
      rec.onresult = (event) => {
        let finalText = '';
        let interimText = '';
        for (let i = event.resultIndex; i < event.results.length; i += 1) {
          const res = event.results[i];
          const chunk = res[0]?.transcript || '';
          if (res.isFinal) finalText += chunk;
          else interimText += chunk;
        }
        const combined = (finalText || interimText).trim();
        if (combined) {
          onTranscriptRef.current(combined, Boolean(finalText.trim()));
        }
      };
      rec.onerror = (event) => {
        if (event.error === 'not-allowed') {
          setVoiceError('Microphone permission denied. Please allow mic access.');
        } else if (event.error !== 'no-speech' && event.error !== 'aborted') {
          setVoiceError(`Voice error: ${event.error}`);
        }
        setListening(false);
      };
      rec.onend = () => {
        setListening(false);
        recRef.current = null;
      };
      recRef.current = rec;
      setListening(true);
      rec.start();
    } catch {
      setVoiceError('Could not start microphone.');
      setListening(false);
    }
  }, [lang, stopListening]);

  const speak = useCallback(
    (rawText: string) => {
      if (!ttsSupported || !rawText.trim()) return;
      try {
        window.speechSynthesis.cancel();
        // Strip basic markdown symbols so TTS sounds natural
        const cleaned = rawText
          .replace(/[*_`#>]/g, ' ')
          .replace(/₹\s*(\d+)/g, 'rupees $1')
          .replace(/\s+/g, ' ')
          .trim()
          .slice(0, 600);
        const utter = new SpeechSynthesisUtterance(cleaned);
        utter.lang = lang;
        utter.rate = 1.02;
        utter.onstart = () => setSpeaking(true);
        utter.onend = () => setSpeaking(false);
        utter.onerror = () => setSpeaking(false);
        window.speechSynthesis.speak(utter);
      } catch {
        setSpeaking(false);
      }
    },
    [lang, ttsSupported]
  );

  const stopSpeaking = useCallback(() => {
    if (!ttsSupported) return;
    window.speechSynthesis.cancel();
    setSpeaking(false);
  }, [ttsSupported]);

  useEffect(() => {
    return () => {
      try {
        recRef.current?.stop();
      } catch {
        // ignore
      }
      if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
        window.speechSynthesis.cancel();
      }
    };
  }, []);

  return {
    sttSupported,
    ttsSupported,
    listening,
    speaking,
    lang,
    setLang,
    autoSpeak,
    setAutoSpeak,
    voiceError,
    setVoiceError,
    startListening,
    stopListening,
    speak,
    stopSpeaking,
  };
}
