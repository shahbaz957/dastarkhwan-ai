"use client";

import { useCallback, useEffect, useState } from "react";
import { deleteReservation, getReservations, updateReservation } from "@/lib/admin-api";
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
  const [busyId, setBusyId] = useState<string | null>(null);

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

  async function setStatus(id: string, status: string) {
    setBusyId(id);
    setError(null);
    try {
      await updateReservation(id, { status });
      setReservations((prev) =>
        prev.map((r) => (r.reservation_id === id ? { ...r, status } : r))
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update reservation");
    } finally {
      setBusyId(null);
    }
  }

  async function remove(id: string) {
    setBusyId(id);
    setError(null);
    try {
      await deleteReservation(id);
      setReservations((prev) => prev.filter((r) => r.reservation_id !== id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete reservation");
    } finally {
      setBusyId(null);
    }
  }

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
        subtitle="Manage bookings, seat guests, mark completed/no-show, or cancel"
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
              <th className="p-4 font-bold">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-admin-border text-base">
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
                <td className="p-4">
                  <div className="flex flex-wrap gap-2">
                    {r.status === "confirmed" && (
                      <button
                        type="button"
                        onClick={() => setStatus(r.reservation_id, "seated")}
                        disabled={busyId === r.reservation_id}
                        className="admin-btn-primary text-xs py-1 px-2.5"
                      >
                        Seat
                      </button>
                    )}
                    {r.status === "seated" && (
                      <button
                        type="button"
                        onClick={() => setStatus(r.reservation_id, "completed")}
                        disabled={busyId === r.reservation_id}
                        className="admin-btn-primary text-xs py-1 px-2.5"
                      >
                        Complete
                      </button>
                    )}
                    {r.status === "confirmed" && (
                      <>
                        <button
                          type="button"
                          onClick={() => setStatus(r.reservation_id, "cancelled")}
                          disabled={busyId === r.reservation_id}
                          className="admin-btn-secondary text-xs py-1 px-2.5"
                        >
                          Cancel
                        </button>
                        <button
                          type="button"
                          onClick={() => setStatus(r.reservation_id, "no_show")}
                          disabled={busyId === r.reservation_id}
                          className="admin-btn-secondary text-xs py-1 px-2.5"
                        >
                          No Show
                        </button>
                      </>
                    )}
                    <button
                      type="button"
                      onClick={() => remove(r.reservation_id)}
                      disabled={busyId === r.reservation_id}
                      className="admin-btn-secondary text-xs py-1 px-2.5"
                    >
                      Delete
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
