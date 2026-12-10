"use client";

import { useEffect, useState } from "react";
import type { MenuItem } from "@/types/customer";
import { useCustomer } from "@/context/CustomerContext";

interface DealCustomizeSheetProps {
  deal: MenuItem | null;
  menu: MenuItem[];
  onClose: () => void;
}

export function DealCustomizeSheet({
  deal,
  menu,
  onClose,
}: DealCustomizeSheetProps) {
  const { sendChatMessage, people, activePerson, chatLoading } = useCustomer();

  const [selections, setSelections] = useState<Record<string, string>>({});
  const [modifiers, setModifiers] = useState<Record<string, string>>({});
  const [selectedPerson, setSelectedPerson] = useState<string>(
    activePerson || ""
  );
  const [validationError, setValidationError] = useState<string | null>(null);

  useEffect(() => {
    if (!deal) return;
    const initialSlots: Record<string, string> = {};
    deal.slots?.forEach((slot) => {
      if (slot.required && slot.choices.length > 0) {
        initialSlots[slot.slot_id] = slot.choices[0].item_id;
      }
    });
    setSelections(initialSlots);

    const initialMods: Record<string, string> = {};
    deal.modifiers?.forEach((mod) => {
      initialMods[mod.name] = mod.default || mod.options[0] || "";
    });
    setModifiers(initialMods);
    setSelectedPerson(activePerson || "");
    setValidationError(null);
  }, [deal, activePerson]);

  if (!deal) return null;

  const getItemName = (itemId: string) =>
    menu.find((m) => m.id === itemId)?.name || itemId.replaceAll("_", " ");

  const isChoiceAvailable = (itemId: string) => {
    const found = menu.find((m) => m.id === itemId);
    return found ? found.available : true;
  };

  const handleAddDeal = async () => {
    // Enforce required slots before sending to agent
    const missing = (deal.slots || []).filter(
      (slot) => slot.required && !selections[slot.slot_id]
    );
    if (missing.length > 0) {
      setValidationError(
        `Please select: ${missing.map((s) => s.label).join(", ")}`
      );
      return;
    }

    const slotParts = (deal.slots || [])
      .filter((s) => selections[s.slot_id])
      .map((s) => `${s.label}: ${getItemName(selections[s.slot_id])}`);

    const modParts = Object.entries(modifiers)
      .filter(([, val]) => Boolean(val))
      .map(([k, val]) => `${k.replaceAll("_", " ")}: ${val}`);

    const personSuffix = selectedPerson ? ` for ${selectedPerson}` : "";
    const orderPrompt = `Add ${deal.name} (${[...slotParts, ...modParts].join(
      ", "
    )})${personSuffix}`;

    onClose();
    await sendChatMessage(orderPrompt, "text");
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-black/50 p-0 sm:items-center sm:p-4"
      role="dialog"
      aria-modal="true"
      aria-label={`Customize ${deal.name}`}
    >
      <div className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-t-2xl bg-white p-5 shadow-2xl sm:rounded-2xl">
        <div className="flex items-start justify-between border-b border-zinc-200 pb-3">
          <div>
            <span className="inline-block rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-800">
              Customizable Deal
            </span>
            <h2 className="mt-1 text-xl font-bold text-zinc-900">
              {deal.name}
            </h2>
            <p className="text-sm text-zinc-600">
              Base price: Rs {deal.price.toLocaleString()} • ~
              {deal.prep_time_minutes} mins
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-zinc-500 hover:bg-zinc-100 hover:text-zinc-900"
            aria-label="Close"
          >
            ✕
          </button>
        </div>

        <div className="mt-4 space-y-5">
          {(deal.slots || []).map((slot) => (
            <fieldset key={slot.slot_id} className="space-y-2">
              <div className="flex items-center justify-between">
                <legend className="text-sm font-semibold text-zinc-900">
                  {slot.label}
                </legend>
                <span
                  className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                    slot.required
                      ? "bg-red-50 text-red-700"
                      : "bg-zinc-100 text-zinc-600"
                  }`}
                >
                  {slot.required ? "Required" : "Optional"}
                </span>
              </div>

              <div className="space-y-1.5">
                {!slot.required && (
                  <label className="flex cursor-pointer items-center justify-between rounded-xl border border-zinc-200 px-3 py-2 text-sm hover:bg-zinc-50">
                    <span className="flex items-center gap-2.5">
                      <input
                        type="radio"
                        name={`slot-${slot.slot_id}`}
                        checked={!selections[slot.slot_id]}
                        onChange={() =>
                          setSelections((prev) => {
                            const copy = { ...prev };
                            delete copy[slot.slot_id];
                            return copy;
                          })
                        }
                        className="accent-amber-600"
                      />
                      <span className="text-zinc-700">No {slot.label}</span>
                    </span>
                    <span className="text-xs text-zinc-500">+Rs 0</span>
                  </label>
                )}

                {slot.choices.map((choice) => {
                  const available = isChoiceAvailable(choice.item_id);
                  const checked = selections[slot.slot_id] === choice.item_id;
                  return (
                    <label
                      key={choice.item_id}
                      className={`flex items-center justify-between rounded-xl border px-3 py-2.5 text-sm transition-colors ${
                        !available
                          ? "cursor-not-allowed border-zinc-100 bg-zinc-50 text-zinc-400"
                          : checked
                          ? "cursor-pointer border-amber-500 bg-amber-50/70"
                          : "cursor-pointer border-zinc-200 hover:bg-zinc-50"
                      }`}
                    >
                      <span className="flex items-center gap-2.5">
                        <input
                          type="radio"
                          name={`slot-${slot.slot_id}`}
                          disabled={!available}
                          checked={checked}
                          onChange={() =>
                            setSelections((prev) => ({
                              ...prev,
                              [slot.slot_id]: choice.item_id,
                            }))
                          }
                          className="accent-amber-600"
                        />
                        <span className="font-medium">
                          {getItemName(choice.item_id)}
                        </span>
                        {!available && (
                          <span className="rounded bg-zinc-200 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-zinc-600">
                            Sold out
                          </span>
                        )}
                      </span>
                      <span className="text-xs font-medium text-zinc-600">
                        {choice.price_delta > 0
                          ? `+Rs ${choice.price_delta}`
                          : "Included"}
                      </span>
                    </label>
                  );
                })}
              </div>
            </fieldset>
          ))}

          {deal.modifiers?.map((mod) => (
            <fieldset key={mod.name} className="space-y-2">
              <legend className="text-sm font-semibold capitalize text-zinc-900">
                {mod.name.replaceAll("_", " ")}
              </legend>
              <div className="flex flex-wrap gap-2">
                {mod.options.map((opt) => {
                  const active = modifiers[mod.name] === opt;
                  return (
                    <button
                      key={opt}
                      type="button"
                      onClick={() =>
                        setModifiers((prev) => ({ ...prev, [mod.name]: opt }))
                      }
                      className={`rounded-lg border px-3 py-1.5 text-xs font-medium capitalize transition-colors ${
                        active
                          ? "border-amber-600 bg-amber-600 text-white"
                          : "border-zinc-200 bg-white text-zinc-700 hover:bg-zinc-50"
                      }`}
                    >
                      {opt.replaceAll("_", " ")}
                    </button>
                  );
                })}
              </div>
            </fieldset>
          ))}

          {/* Group Ordering person assignment (Module 5) */}
          <div className="space-y-1.5">
            <label className="block text-sm font-semibold text-zinc-900">
              Assign to Person (Optional — Group Order)
            </label>
            <select
              value={selectedPerson}
              onChange={(e) => setSelectedPerson(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm text-zinc-900"
            >
              <option value="">Shared / No label</option>
              {people.map((p) => (
                <option key={p} value={p}>
                  {p}
                </option>
              ))}
            </select>
          </div>

          {validationError && (
            <p className="rounded-lg bg-red-50 px-3 py-2 text-xs font-medium text-red-700">
              {validationError}
            </p>
          )}
        </div>

        <div className="mt-6 flex items-center justify-between gap-3 border-t border-zinc-200 pt-4">
          <p className="text-xs text-zinc-500">
            Final total &amp; tax calculated by server
          </p>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-zinc-300 px-4 py-2 text-sm font-medium text-zinc-700 hover:bg-zinc-50"
            >
              Cancel
            </button>
            <button
              type="button"
              disabled={chatLoading}
              onClick={handleAddDeal}
              className="rounded-xl bg-amber-600 px-5 py-2 text-sm font-semibold text-white hover:bg-amber-700 disabled:opacity-50"
            >
              Add Deal to Order
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}