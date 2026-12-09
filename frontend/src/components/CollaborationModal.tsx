"use client";

import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, ApiError } from "@/lib/api";
import { collaborationSchema, type CollaborationFormValues } from "@/lib/schemas";
import type { Collaboration } from "@/types/api";
import { Button, Input, Label, Modal, Textarea } from "@/components/ui/primitives";

export function CollaborationModal({
  open,
  onClose,
  existing,
}: {
  open: boolean;
  onClose: () => void;
  existing?: Collaboration | null;
}) {
  const queryClient = useQueryClient();
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<CollaborationFormValues>({
    resolver: zodResolver(collaborationSchema),
    defaultValues: {
      brand_name: "",
      agency_name: "",
      contact_person: "",
      contact_email: "",
      contact_phone: "",
      amount: undefined,
      due_date: "",
      notes: "",
    },
  });

  useEffect(() => {
    if (open) {
      setServerError(null);
      if (existing) {
        reset({
          brand_name: existing.brand_name,
          agency_name: existing.agency_name || "",
          contact_person: existing.contact_person,
          contact_email: existing.contact_email || "",
          contact_phone: existing.contact_phone || "",
          amount: existing.amount,
          due_date: existing.due_date,
          notes: existing.notes || "",
        });
      } else {
        reset({
          brand_name: "",
          agency_name: "",
          contact_person: "",
          contact_email: "",
          contact_phone: "",
          amount: undefined,
          due_date: "",
          notes: "",
        });
      }
    }
  }, [open, existing, reset]);

  const mutation = useMutation({
    mutationFn: async (values: CollaborationFormValues) => {
      const payload = {
        brand_name: values.brand_name,
        agency_name: values.agency_name || null,
        contact_person: values.contact_person,
        contact_email: values.contact_email || null,
        contact_phone: values.contact_phone || null,
        amount: values.amount,
        due_date: values.due_date,
        notes: values.notes || null,
      };
      if (existing) {
        return api.updateCollaboration(existing.id, payload);
      }
      return api.createCollaboration(payload);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["collaborations"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      if (existing) {
        queryClient.invalidateQueries({ queryKey: ["collaboration", existing.id] });
      }
      onClose();
    },
    onError: (err) => {
      if (err instanceof ApiError) {
        setServerError(err.message);
      } else {
        setServerError("Failed to save collaboration.");
      }
    },
  });

  return (
    <Modal open={open} onClose={onClose} title={existing ? "Edit Collaboration" : "New Brand Collaboration"}>
      {serverError && (
        <div className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">
          {serverError}
        </div>
      )}

      <form onSubmit={handleSubmit((vals) => mutation.mutate(vals))} className="space-y-4">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <Label htmlFor="brand_name">Brand Name *</Label>
            <Input id="brand_name" placeholder="Boat" {...register("brand_name")} />
            {errors.brand_name && <p className="mt-1 text-xs text-rose-600">{errors.brand_name.message}</p>}
          </div>
          <div>
            <Label htmlFor="agency_name">Agency (optional)</Label>
            <Input id="agency_name" placeholder="Chtrbox" {...register("agency_name")} />
          </div>
        </div>

        <div>
          <Label htmlFor="contact_person">Contact Person *</Label>
          <Input id="contact_person" placeholder="Rahul Sharma" {...register("contact_person")} />
          {errors.contact_person && <p className="mt-1 text-xs text-rose-600">{errors.contact_person.message}</p>}
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <Label htmlFor="contact_email">Contact Email</Label>
            <Input id="contact_email" type="email" placeholder="rahul@brand.com" {...register("contact_email")} />
            {errors.contact_email && <p className="mt-1 text-xs text-rose-600">{errors.contact_email.message}</p>}
          </div>
          <div>
            <Label htmlFor="contact_phone">WhatsApp Phone</Label>
            <Input id="contact_phone" placeholder="+919999999999" {...register("contact_phone")} />
            {errors.contact_phone && <p className="mt-1 text-xs text-rose-600">{errors.contact_phone.message}</p>}
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <Label htmlFor="amount">Deal Amount (INR) *</Label>
            <Input id="amount" type="number" step="0.01" placeholder="50000" {...register("amount")} />
            {errors.amount && <p className="mt-1 text-xs text-rose-600">{errors.amount.message}</p>}
          </div>
          <div>
            <Label htmlFor="due_date">Payment Due Date *</Label>
            <Input id="due_date" type="date" {...register("due_date")} />
            {errors.due_date && <p className="mt-1 text-xs text-rose-600">{errors.due_date.message}</p>}
          </div>
        </div>

        <div>
          <Label htmlFor="notes">Deliverables / Notes</Label>
          <Textarea id="notes" rows={3} placeholder="1 Instagram Reel + 2 Stories..." {...register("notes")} />
        </div>

        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" disabled={mutation.isPending}>
            {mutation.isPending ? "Saving..." : existing ? "Save Changes" : "Create Collaboration"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
