import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import { useRouter } from '../../app/router';
import { useToast } from '../../app/toast';
import {
  api,
  getStoredToken,
  setStoredToken,
  setUnauthorizedHandler,
} from '../../services/api';
import type {
  AddressResponse,
  UserProfileResponse,
  UserPublic,
} from '../../types/api';

interface AuthContextValue {
  token: string | null;
  user: UserPublic | null;
  profile: UserProfileResponse | null;
  allergens: string[];
  addresses: AddressResponse[];
  defaultAddress: AddressResponse | null;
  selectedCity: string;
  setSelectedCity: (city: string) => void;
  initializing: boolean;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (fullName: string, email: string, password: string) => Promise<void>;
  logout: () => void;
  refreshUserData: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);
const CITY_STORAGE_KEY = 'tg_selected_city';

export function AuthProvider({ children }: { children: ReactNode }) {
  const { navigate } = useRouter();
  const { push } = useToast();
  const [token, setToken] = useState<string | null>(() => getStoredToken());
  const [user, setUser] = useState<UserPublic | null>(null);
  const [profile, setProfile] = useState<UserProfileResponse | null>(null);
  const [allergens, setAllergens] = useState<string[]>([]);
  const [addresses, setAddresses] = useState<AddressResponse[]>([]);
  const [selectedCity, setSelectedCityState] = useState<string>(() => {
    try {
      return localStorage.getItem(CITY_STORAGE_KEY) || 'Bengaluru';
    } catch {
      return 'Bengaluru';
    }
  });
  const [initializing, setInitializing] = useState<boolean>(() => Boolean(getStoredToken()));

  const setSelectedCity = useCallback((city: string) => {
    setSelectedCityState(city);
    try {
      localStorage.setItem(CITY_STORAGE_KEY, city);
    } catch {
      // ignore
    }
  }, []);

  const clearSession = useCallback(() => {
    setStoredToken(null);
    setToken(null);
    setUser(null);
    setProfile(null);
    setAllergens([]);
    setAddresses([]);
  }, []);

  const refreshUserData = useCallback(async () => {
    const activeToken = getStoredToken();
    if (!activeToken) {
      clearSession();
      return;
    }
    const [meRes, profRes, algRes, addrRes] = await Promise.all([
      api.me(),
      api.getProfile().catch(() => null),
      api.getAllergens().catch(() => null),
      api.listAddresses().catch(() => [] as AddressResponse[]),
    ]);
    setUser(meRes);
    if (profRes) {
      setProfile(profRes);
      if (profRes.city) setSelectedCityState(profRes.city);
    }
    if (algRes) setAllergens(algRes.allergens);
    setAddresses(addrRes);
  }, [clearSession]);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      clearSession();
      push({
        tone: 'warning',
        title: 'Session expired',
        description: 'Please sign in again to continue.',
      });
      navigate('/login');
    });
    return () => setUnauthorizedHandler(null);
  }, [clearSession, navigate, push]);

  useEffect(() => {
    if (!token) {
      setInitializing(false);
      return;
    }
    let cancelled = false;
    refreshUserData()
      .catch(() => {
        if (!cancelled) clearSession();
      })
      .finally(() => {
        if (!cancelled) setInitializing(false);
      });
    return () => {
      cancelled = true;
    };
  }, [token, refreshUserData, clearSession]);

  const login = useCallback(
    async (email: string, password: string) => {
      const tok = await api.login({ email, password });
      setStoredToken(tok.access_token);
      setToken(tok.access_token);
      const [meRes, profRes, algRes, addrRes] = await Promise.all([
        api.me(),
        api.getProfile().catch(() => null),
        api.getAllergens().catch(() => null),
        api.listAddresses().catch(() => [] as AddressResponse[]),
      ]);
      setUser(meRes);
      if (profRes) {
        setProfile(profRes);
        if (profRes.city) setSelectedCity(profRes.city);
      }
      if (algRes) setAllergens(algRes.allergens);
      setAddresses(addrRes);
    },
    [setSelectedCity]
  );

  const register = useCallback(
    async (fullName: string, email: string, password: string) => {
      await api.register({ full_name: fullName, email, password });
      await login(email, password);
    },
    [login]
  );

  const logout = useCallback(() => {
    clearSession();
    push({ tone: 'info', title: 'Signed out' });
    navigate('/');
  }, [clearSession, navigate, push]);

  const defaultAddress = useMemo(
    () => addresses.find((a) => a.is_default) || addresses[0] || null,
    [addresses]
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      token,
      user,
      profile,
      allergens,
      addresses,
      defaultAddress,
      selectedCity,
      setSelectedCity,
      initializing,
      isAuthenticated: Boolean(token && user),
      login,
      register,
      logout,
      refreshUserData,
    }),
    [
      token,
      user,
      profile,
      allergens,
      addresses,
      defaultAddress,
      selectedCity,
      setSelectedCity,
      initializing,
      login,
      register,
      logout,
      refreshUserData,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
