"use client";

import { useCallback, useEffect, useState } from "react";
import { getReservations } from "@/lib/admin-api";
import {
  EmptyState,
  ErrorState,
  getStatusTone,
  LoadingState,
  PageHeader,
  StatusBadge,
} from "../_components/AdminUI";

type Reservation = Awaited<
  ReturnType<typeof getReservations>
>["reservations"][number];

export default function ReservationsPage() {
  const [reservations, setReservations] = useState<Reservation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const res = await getReservations();
      setReservations(res.reservations);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load reservations"
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (loading) return <LoadingState label="Loading reservations..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (reservations.length === 0) {
    return (
      <EmptyState
        title="No reservations yet"
        description="Confirmed table bookings will appear here."
      />
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Table Reservations"
        subtitle="Verified date, time, party size, and masked phone"
      />

      <div className="admin-card overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="border-b border-admin-border bg-admin-surface-muted text-sm uppercase text-admin-text-muted">
              <th className="p-4 font-bold">ID</th>
              <th className="p-4 font-bold">Guest</th>
              <th className="p-4 font-bold">Phone</th>
              <th className="p-4 font-bold">Date &amp; Time</th>
              <th className="p-4 font-bold">Party Size</th>
              <th className="p-4 font-bold">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-admin-border text-lg">
            {reservations.map((r) => (
              <tr key={r.reservation_id}>
                <td className="p-4 font-bold text-admin-text">
                  {r.reservation_id}
                </td>
                <td className="p-4 font-semibold text-admin-text">{r.name}</td>
                <td className="p-4 text-admin-text-muted">{r.phone_masked}</td>
                <td className="p-4 font-semibold text-admin-text">
                  {r.date} at {r.time}
                </td>
                <td className="p-4 font-bold text-admin-text">
                  {r.party_size} guests
                </td>
                <td className="p-4">
                  <StatusBadge
                    label={r.status}
                    tone={getStatusTone(r.status)}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
