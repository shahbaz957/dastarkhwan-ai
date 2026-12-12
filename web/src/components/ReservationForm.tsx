"use client";

import { useEffect, useState } from "react";
import * as api from "@/lib/api";
import type { ReservationResponse } from "@/types/customer";

const PK_PHONE_REGEX = /^(?:\+92|0)3\d{2}-?\d{7}$/;

export function ReservationForm() {
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [date, setDate] = useState("");
  const [time, setTime] = useState("20:00");

  useEffect(() => {
    setDate(new Date(Date.now() + 86400000).toISOString().slice(0, 10));
  }, []);

  const [partySize, setPartySize] = useState(4);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ReservationResponse | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    const normalizedPhone = phone.replace(/\s+/g, "");
    if (!PK_PHONE_REGEX.test(normalizedPhone)) {
      setError("Please enter a valid Pakistani mobile number (e.g. 0300-1234567 or +923001234567).");
      return;
    }

    setLoading(true);
    try {
      const res = await api.createReservation({
        name: name.trim(),
        phone: normalizedPhone,
        date,
        time,
        party_size: Number(partySize),
      });
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not book table.");
    } finally {
      setLoading(false);
    }
  };

  if (result) {
    return (
      <div className="space-y-4 rounded-2xl border border-emerald-200 bg-emerald-50 p-6">
        <div className="flex items-center justify-between">
          <span className="rounded-full bg-emerald-600 px-3 py-1 text-xs font-bold uppercase text-white">
            {result.status}
          </span>
          <span className="font-mono text-xs font-semibold text-emerald-900">
            ID: {result.reservation_id}
          </span>
        </div>
        <div>
          <h2 className="text-lg font-bold text-emerald-950">Table Reserved!</h2>
          <p className="mt-1 text-sm text-emerald-900">{result.readback}</p>
          <p className="mt-2 text-xs text-emerald-800">
            Date &amp; Time: {new Date(result.starts_at).toLocaleString()}
          </p>
        </div>
        <button
          type="button"
          onClick={() => {
            setResult(null);
            setName("");
            setPhone("");
          }}
          className="rounded-xl bg-emerald-700 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-800"
        >
          Make Another Reservation
        </button>
      </div>
    );
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="space-y-4 rounded-2xl border border-zinc-200 bg-white p-6 shadow-xs"
    >
      <div>
        <h2 className="text-xl font-bold text-zinc-900">Reserve a Table</h2>
        <p className="text-sm text-zinc-500">
          Book online or tell chat (&ldquo;kal raat 8 baje 4 logon ka table&rdquo;).
        </p>
      </div>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <input
          type="text"
          required
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Full Name (e.g. Ali Raza)"
          className="rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900"
        />
        <input
          type="tel"
          required
          value={phone}
          onChange={(e) => setPhone(e.target.value)}
          placeholder="Phone (0300-1234567)"
          className="rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900"
        />
        <input
          type="date"
          required
          value={date}
          onChange={(e) => setDate(e.target.value)}
          className="rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900"
        />
        <input
          type="time"
          required
          value={time}
          onChange={(e) => setTime(e.target.value)}
          className="rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900"
        />
      </div>
      <div className="flex items-center gap-3">
        <label className="text-xs font-semibold text-zinc-700">Guests:</label>
        <input
          type="number"
          min={1}
          max={20}
          required
          value={partySize}
          onChange={(e) => setPartySize(Number(e.target.value))}
          className="w-24 rounded-xl border border-zinc-300 px-3 py-2 text-sm text-zinc-900"
        />
      </div>
      {error && <p className="rounded-xl bg-red-50 px-3 py-2 text-xs text-red-700">{error}</p>}
      <button
        type="submit"
        disabled={loading}
        className="w-full rounded-xl bg-amber-600 py-3 text-sm font-bold text-white hover:bg-amber-700 disabled:opacity-50 sm:w-auto sm:px-8"
      >
        {loading ? "Booking..." : "Confirm Table Reservation"}
      </button>
    </form>
  );
}