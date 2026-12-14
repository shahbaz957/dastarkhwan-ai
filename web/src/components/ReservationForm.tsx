"use client";

import { useEffect, useState } from "react";
import * as api from "@/lib/api";
import type { ReservationResponse } from "@/types/customer";
import {
  Button,
  Card,
  CardTitle,
  FieldGroup,
  Input,
  Label,
  Muted,
} from "@/components/ui";
import { Badge } from "@/components/ui/Badge";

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
      setError(
        "Please enter a valid Pakistani mobile number (e.g. 0300-1234567 or +923001234567)."
      );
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
      <Card className="space-y-4 border-emerald-brand/30 bg-success-soft">
        <div className="flex items-center justify-between">
          <Badge
            tone="success"
            className="bg-emerald-brand text-white normal-case tracking-normal"
          >
            {result.status}
          </Badge>
          <span className="font-mono text-xs font-semibold text-emerald-brand">
            ID: {result.reservation_id}
          </span>
        </div>
        <div>
          <CardTitle className="text-emerald-brand">Table Reserved!</CardTitle>
          <Muted className="mt-1 text-emerald-brand">{result.readback}</Muted>
          <p className="mt-2 text-xs text-emerald-brand/80">
            Date &amp; Time: {new Date(result.starts_at).toLocaleString()}
          </p>
        </div>
        <Button
          variant="primary"
          size="md"
          pill={false}
          onClick={() => {
            setResult(null);
            setName("");
            setPhone("");
          }}
        >
          Make Another Reservation
        </Button>
      </Card>
    );
  }

  return (
    <form onSubmit={handleSubmit}>
      <Card variant="flat" className="space-y-4 shadow-xs">
        <div>
          <CardTitle>Reserve a Table</CardTitle>
          <Muted>
            Book online or tell chat (&ldquo;kal raat 8 baje 4 logon ka table&rdquo;).
          </Muted>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Input
            type="text"
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Full Name (e.g. Ali Raza)"
          />
          <Input
            type="tel"
            required
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            placeholder="Phone (0300-1234567)"
          />
          <Input
            type="date"
            required
            value={date}
            onChange={(e) => setDate(e.target.value)}
          />
          <Input
            type="time"
            required
            value={time}
            onChange={(e) => setTime(e.target.value)}
          />
        </div>
        <FieldGroup className="flex flex-row items-center gap-3">
          <Label>Guests:</Label>
          <Input
            type="number"
            min={1}
            max={20}
            required
            value={partySize}
            onChange={(e) => setPartySize(Number(e.target.value))}
            className="w-24"
          />
        </FieldGroup>
        {error && (
          <p className="rounded-md bg-danger-soft px-3 py-2 text-xs text-danger">
            {error}
          </p>
        )}
        <Button
          type="submit"
          disabled={loading}
          fullWidth
          className="sm:w-auto sm:px-8"
          size="lg"
          pill={false}
        >
          {loading ? "Booking..." : "Confirm Table Reservation"}
        </Button>
      </Card>
    </form>
  );
}