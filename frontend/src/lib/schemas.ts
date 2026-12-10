import { z } from "zod";

export const registerSchema = z.object({
  name: z.string().trim().min(2, "Name must be at least 2 characters").max(100),
  email: z.string().trim().email("Enter a valid email address").max(255),
  password: z
    .string()
    .min(8, "Password must be at least 8 characters")
    .max(72)
    .regex(/[A-Za-z]/, "Must include at least one letter")
    .regex(/\d/, "Must include at least one number"),
});

export const loginSchema = z.object({
  email: z.string().trim().email("Enter a valid email address"),
  password: z.string().min(1, "Password is required"),
});

export const otpRequestSchema = z.object({
  email: z.string().trim().email("Enter a valid email address"),
  channel: z.enum(["EMAIL", "WHATSAPP"]).default("EMAIL"),
  phone: z
    .string()
    .trim()
    .regex(/^\+?\d{8,20}$/, "Enter 8–20 digits with country code (e.g. +919876543210)")
    .optional()
    .or(z.literal("")),
});

export const otpVerifySchema = z.object({
  otp: z
    .string()
    .trim()
    .regex(/^\d{6}$/, "Enter the 6-digit verification code"),
});

export const whatsappTestSchema = z.object({
  to_phone: z
    .string()
    .trim()
    .regex(/^\+?\d{8,20}$/, "Enter 8–20 digits with country code (e.g. +919876543210)"),
  message: z.string().trim().min(1, "Message is required").max(1500),
});

export const profileSchema = z.object({
  name: z.string().trim().min(2, "Name must be at least 2 characters").max(100),
  phone: z
    .string()
    .trim()
    .regex(/^\+?\d{8,20}$/, "Enter 8–20 digits with country code (e.g. +919876543210)")
    .optional()
    .or(z.literal("")),
  upi_id: z
    .string()
    .trim()
    .regex(/^[a-zA-Z0-9.\-_]{2,64}@[a-zA-Z0-9]{2,32}$/, "Enter a valid UPI ID (e.g. name@okaxis)")
    .optional()
    .or(z.literal("")),
});

export const collaborationSchema = z.object({
  brand_name: z.string().trim().min(1, "Brand name is required").max(120),
  agency_name: z.string().trim().max(120).optional().or(z.literal("")),
  contact_person: z.string().trim().min(1, "Contact person is required").max(100),
  contact_email: z.string().trim().email("Enter a valid email").max(255).optional().or(z.literal("")),
  contact_phone: z
    .string()
    .trim()
    .regex(/^\+?\d{8,20}$/, "Enter 8–20 digits with optional +")
    .optional()
    .or(z.literal("")),
  amount: z.coerce.number().positive("Amount must be greater than 0"),
  due_date: z.string().min(1, "Due date is required"),
  notes: z.string().trim().max(2000).optional().or(z.literal("")),
});

export const paymentSchema = z.object({
  amount: z.coerce.number().positive("Amount must be greater than 0"),
  paid_date: z.string().optional().or(z.literal("")),
  reference: z.string().trim().max(120).optional().or(z.literal("")),
});

export type RegisterFormValues = z.infer<typeof registerSchema>;
export type LoginFormValues = z.infer<typeof loginSchema>;
export type OTPRequestFormValues = z.infer<typeof otpRequestSchema>;
export type OTPVerifyFormValues = z.infer<typeof otpVerifySchema>;
export type WhatsAppTestFormValues = z.infer<typeof whatsappTestSchema>;
export type ProfileFormValues = z.infer<typeof profileSchema>;
export type CollaborationFormValues = z.infer<typeof collaborationSchema>;
export type PaymentFormValues = z.infer<typeof paymentSchema>;
