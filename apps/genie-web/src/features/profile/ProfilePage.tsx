import { useEffect, useState, type FormEvent } from 'react';
import { useToast } from '../../app/toast';
import {
  CheckIcon,
  LogoutIcon,
  MapPinIcon,
  PlusIcon,
  ShieldCheckIcon,
  TrashIcon,
} from '../../components/ui/Icons';
import { Badge, Button, Card, Input } from '../../components/ui/Primitives';
import { api, ApiError } from '../../services/api';
import type { AddressPayload, DietaryPreference } from '../../types/api';
import {
  CANONICAL_ALLERGENS,
  CITIES,
  DIET_OPTIONS,
  cn,
} from '../../utils/format';
import { useAuth } from '../auth/AuthContext';

const EMPTY_ADDR: AddressPayload = {
  label: 'Home',
  recipient_name: '',
  phone_number: '',
  address_line: '',
  city: 'Bengaluru',
  state: 'Karnataka',
  postal_code: '',
  is_default: false,
};

export function ProfilePage() {
  const { push } = useToast();
  const {
    user,
    profile,
    allergens: savedAllergens,
    addresses,
    logout,
    refreshUserData,
    setSelectedCity,
  } = useAuth();

  const [diet, setDiet] = useState<DietaryPreference>(profile?.dietary_preference || 'veg');
  const [budget, setBudget] = useState<string>(
    profile?.default_budget_inr ? String(profile.default_budget_inr) : ''
  );
  const [city, setCity] = useState<string>(profile?.city || 'Bengaluru');
  const [selectedAllergens, setSelectedAllergens] = useState<string[]>(savedAllergens);
  const [savingPrefs, setSavingPrefs] = useState(false);

  const [showAddrForm, setShowAddrForm] = useState(false);
  const [editingAddrId, setEditingAddrId] = useState<string | null>(null);
  const [addrForm, setAddrForm] = useState<AddressPayload>(EMPTY_ADDR);
  const [savingAddr, setSavingAddr] = useState(false);

  useEffect(() => {
    if (profile) {
      setDiet(profile.dietary_preference);
      setBudget(profile.default_budget_inr ? String(profile.default_budget_inr) : '');
      if (profile.city) setCity(profile.city);
    }
  }, [profile]);

  useEffect(() => {
    setSelectedAllergens(savedAllergens);
  }, [savedAllergens]);

  const toggleAllergen = (code: string) => {
    setSelectedAllergens((prev) =>
      prev.includes(code) ? prev.filter((c) => c !== code) : [...prev, code]
    );
  };

  const savePreferences = async (e: FormEvent) => {
    e.preventDefault();
    const budgetNum = budget.trim() ? Number(budget) : null;
    if (budgetNum !== null && (!Number.isInteger(budgetNum) || budgetNum <= 0)) {
      push({ tone: 'error', title: 'Budget must be a positive whole number in INR.' });
      return;
    }
    setSavingPrefs(true);
    try {
      await Promise.all([
        api.updateProfile({
          dietary_preference: diet,
          default_budget_inr: budgetNum,
          city: city || null,
        }),
        api.updateAllergens(selectedAllergens),
      ]);
      if (city) setSelectedCity(city);
      await refreshUserData();
      push({ tone: 'success', title: 'Dietary profile & allergens saved' });
    } catch (err) {
      push({
        tone: 'error',
        title: 'Could not save preferences',
        description: err instanceof ApiError ? err.message : 'Please try again.',
      });
    } finally {
      setSavingPrefs(false);
    }
  };

  const openNewAddress = () => {
    setEditingAddrId(null);
    setAddrForm({ ...EMPTY_ADDR, recipient_name: user?.full_name || '', city });
    setShowAddrForm(true);
  };

  const openEditAddress = (id: string) => {
    const existing = addresses.find((a) => a.id === id);
    if (!existing) return;
    setEditingAddrId(id);
    setAddrForm({
      label: existing.label,
      recipient_name: existing.recipient_name,
      phone_number: existing.phone_number,
      address_line: existing.address_line,
      city: existing.city,
      state: existing.state,
      postal_code: existing.postal_code,
      is_default: existing.is_default,
    });
    setShowAddrForm(true);
  };

  const saveAddress = async (e: FormEvent) => {
    e.preventDefault();
    setSavingAddr(true);
    try {
      if (editingAddrId) {
        await api.updateAddress(editingAddrId, addrForm);
        push({ tone: 'success', title: 'Address updated' });
      } else {
        await api.createAddress(addrForm);
        push({ tone: 'success', title: 'Address added' });
      }
      setShowAddrForm(false);
      await refreshUserData();
    } catch (err) {
      push({
        tone: 'error',
        title: 'Could not save address',
        description: err instanceof ApiError ? err.message : 'Check phone/PIN format.',
      });
    } finally {
      setSavingAddr(false);
    }
  };

  const removeAddress = async (id: string) => {
    try {
      await api.deleteAddress(id);
      await refreshUserData();
      push({ tone: 'info', title: 'Address removed' });
    } catch (err) {
      push({
        tone: 'error',
        title: 'Could not delete address',
        description: err instanceof ApiError ? err.message : 'Please try again.',
      });
    }
  };

  const markDefault = async (id: string) => {
    try {
      await api.setDefaultAddress(id);
      await refreshUserData();
      push({ tone: 'success', title: 'Default address updated' });
    } catch (err) {
      push({
        tone: 'error',
        title: 'Failed to update default',
        description: err instanceof ApiError ? err.message : 'Please try again.',
      });
    }
  };

  return (
    <div className="mx-auto max-w-[1040px] space-y-6 px-4 py-8 sm:px-6 lg:px-8">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-[var(--border)] pb-6">
        <div className="flex items-center gap-4">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-[var(--brand-soft)] font-display text-2xl font-semibold text-[var(--brand)]">
            {(user?.full_name || user?.email || 'U').slice(0, 1).toUpperCase()}
          </div>
          <div>
            <h1 className="font-display text-3xl font-medium text-[var(--ink)]">
              {user?.full_name}
            </h1>
            <p className="text-sm text-[var(--ink-secondary)]">{user?.email}</p>
          </div>
        </div>
        <Button variant="secondary" size="sm" onClick={logout}>
          <LogoutIcon className="h-4 w-4" />
          Sign out
        </Button>
      </div>

      {/* Dietary, Allergens & Budget */}
      <Card className="p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-display text-2xl font-medium text-[var(--ink)]">
              Dietary Profile &amp; Allergens
            </h2>
            <p className="mt-0.5 text-xs text-[var(--ink-secondary)]">
              Enforced authoritatively by the backend across cart validation and Genie AI.
            </p>
          </div>
          <Badge tone="green">
            <ShieldCheckIcon className="h-3 w-3" />
            Server enforced
          </Badge>
        </div>

        <form onSubmit={savePreferences} className="mt-6 space-y-6">
          <div>
            <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
              Dietary preference
            </p>
            <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
              {DIET_OPTIONS.map((opt) => {
                const active = diet === opt.value;
                return (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => setDiet(opt.value)}
                    className={cn(
                      'cursor-pointer rounded-2xl border p-3.5 text-left transition',
                      active
                        ? 'border-[var(--brand)] bg-[var(--brand-soft)]/60'
                        : 'border-[var(--border)] bg-[var(--surface)] hover:border-[var(--border-strong)]'
                    )}
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-sm font-semibold text-[var(--ink)]">{opt.label}</span>
                      {active && <CheckIcon className="h-4 w-4 text-[var(--brand)]" />}
                    </div>
                    <p className="mt-1 text-[11px] text-[var(--ink-muted)]">{opt.hint}</p>
                  </button>
                );
              })}
            </div>
          </div>

          <div>
            <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
              Allergen restrictions (7 canonical catalog codes)
            </p>
            <div className="flex flex-wrap gap-2">
              {CANONICAL_ALLERGENS.map((alg) => {
                const active = selectedAllergens.includes(alg.code);
                return (
                  <button
                    key={alg.code}
                    type="button"
                    onClick={() => toggleAllergen(alg.code)}
                    className={cn(
                      'cursor-pointer rounded-full border px-3.5 py-1.5 text-xs font-semibold transition',
                      active
                        ? 'border-[var(--danger)] bg-[var(--danger-soft)] text-[var(--danger)]'
                        : 'border-[var(--border-strong)] bg-[var(--surface)] text-[var(--ink-secondary)] hover:text-[var(--ink)]'
                    )}
                  >
                    {active ? `Restrict: ${alg.label}` : alg.label}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="pref-city" className="mb-1.5 block text-xs font-semibold text-[var(--ink)]">
                Preferred city
              </label>
              <select
                id="pref-city"
                value={city}
                onChange={(e) => setCity(e.target.value)}
                className="h-11 w-full rounded-xl border border-[var(--border-strong)] bg-[var(--surface)] px-3.5 text-sm text-[var(--ink)]"
              >
                {CITIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="pref-budget" className="mb-1.5 block text-xs font-semibold text-[var(--ink)]">
                Default budget per order (₹ INR)
              </label>
              <Input
                id="pref-budget"
                type="number"
                min={50}
                max={100000}
                placeholder="e.g. 500"
                value={budget}
                onChange={(e) => setBudget(e.target.value)}
              />
            </div>
          </div>

          <Button type="submit" disabled={savingPrefs}>
            {savingPrefs ? 'Saving...' : 'Save Preferences'}
          </Button>
        </form>
      </Card>

      {/* Delivery Addresses */}
      <Card className="p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-2xl font-medium text-[var(--ink)]">
              Saved Delivery Addresses
            </h2>
            <p className="mt-0.5 text-xs text-[var(--ink-secondary)]">
              Validated for Indian 10-digit mobile numbers and 6-digit PIN codes.
            </p>
          </div>
          <Button size="sm" onClick={openNewAddress}>
            <PlusIcon className="h-4 w-4" />
            Add address
          </Button>
        </div>

        {showAddrForm && (
          <form
            onSubmit={saveAddress}
            className="animate-fade-up mt-5 grid gap-3 rounded-2xl border border-[var(--border-strong)] bg-[var(--surface-muted)]/60 p-4 sm:grid-cols-2"
          >
            <div>
              <label className="mb-1 block text-xs font-semibold text-[var(--ink)]">Label</label>
              <Input
                required
                placeholder="Home / Work"
                value={addrForm.label}
                onChange={(e) => setAddrForm((f) => ({ ...f, label: e.target.value }))}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-[var(--ink)]">Recipient name</label>
              <Input
                required
                placeholder="Full name"
                value={addrForm.recipient_name}
                onChange={(e) => setAddrForm((f) => ({ ...f, recipient_name: e.target.value }))}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-[var(--ink)]">Mobile (+91)</label>
              <Input
                required
                placeholder="+919876543210"
                value={addrForm.phone_number}
                onChange={(e) => setAddrForm((f) => ({ ...f, phone_number: e.target.value }))}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-[var(--ink)]">PIN code</label>
              <Input
                required
                placeholder="560001"
                value={addrForm.postal_code}
                onChange={(e) => setAddrForm((f) => ({ ...f, postal_code: e.target.value }))}
              />
            </div>
            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs font-semibold text-[var(--ink)]">Street address</label>
              <Input
                required
                placeholder="12 MG Road, Indiranagar"
                value={addrForm.address_line}
                onChange={(e) => setAddrForm((f) => ({ ...f, address_line: e.target.value }))}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-[var(--ink)]">City</label>
              <Input
                required
                value={addrForm.city}
                onChange={(e) => setAddrForm((f) => ({ ...f, city: e.target.value }))}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-[var(--ink)]">State</label>
              <Input
                required
                value={addrForm.state}
                onChange={(e) => setAddrForm((f) => ({ ...f, state: e.target.value }))}
              />
            </div>
            <label className="flex items-center gap-2 text-xs text-[var(--ink)] sm:col-span-2">
              <input
                type="checkbox"
                checked={Boolean(addrForm.is_default)}
                onChange={(e) => setAddrForm((f) => ({ ...f, is_default: e.target.checked }))}
                className="accent-[var(--brand)]"
              />
              Set as default delivery address
            </label>
            <div className="flex gap-2 sm:col-span-2">
              <Button type="submit" size="sm" disabled={savingAddr}>
                {savingAddr ? 'Saving...' : editingAddrId ? 'Update address' : 'Save address'}
              </Button>
              <Button type="button" variant="ghost" size="sm" onClick={() => setShowAddrForm(false)}>
                Cancel
              </Button>
            </div>
          </form>
        )}

        <div className="mt-5 space-y-3">
          {addresses.length === 0 ? (
            <p className="rounded-xl border border-dashed border-[var(--border-strong)] p-6 text-center text-xs text-[var(--ink-muted)]">
              No saved addresses yet. Add one to preview and place orders.
            </p>
          ) : (
            addresses.map((addr) => (
              <div
                key={addr.id}
                className="flex flex-col justify-between gap-3 rounded-2xl border border-[var(--border)] bg-[var(--bg)] p-4 sm:flex-row sm:items-center"
              >
                <div className="flex items-start gap-3">
                  <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-[var(--surface-muted)] text-[var(--brand)]">
                    <MapPinIcon className="h-4 w-4" />
                  </span>
                  <div className="text-xs">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-[var(--ink)]">{addr.label}</span>
                      {addr.is_default && <Badge tone="green">Default</Badge>}
                    </div>
                    <p className="mt-0.5 text-[var(--ink-secondary)]">
                      {addr.recipient_name} · {addr.phone_number}
                    </p>
                    <p className="mt-0.5 text-[var(--ink-muted)]">
                      {addr.address_line}, {addr.city}, {addr.state} — {addr.postal_code}
                    </p>
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  {!addr.is_default && (
                    <Button variant="ghost" size="sm" onClick={() => void markDefault(addr.id)}>
                      Set default
                    </Button>
                  )}
                  <Button variant="secondary" size="sm" onClick={() => openEditAddress(addr.id)}>
                    Edit
                  </Button>
                  <button
                    type="button"
                    aria-label={`Delete ${addr.label}`}
                    onClick={() => void removeAddress(addr.id)}
                    className="cursor-pointer rounded-full p-2 text-[var(--ink-muted)] transition hover:bg-[var(--danger-soft)] hover:text-[var(--danger)]"
                  >
                    <TrashIcon className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      </Card>
    </div>
  );
}
