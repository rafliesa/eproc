import * as Dialog from "@radix-ui/react-dialog";
import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Link2, Plus, X } from "lucide-react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { addSource, sourceUrlSchema, type Source } from "./api";

const schema = z.object({ url: sourceUrlSchema });

export function AddSource({
  disabled,
  onSave,
}: {
  disabled: boolean;
  onSave: (source: Source, created: boolean) => Promise<void>;
}) {
  const [open, setOpen] = useState(false);
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm({ resolver: zodResolver(schema) });
  const save = useMutation({
    mutationFn: addSource,
    onSuccess: async ({ source, created }) => {
      await onSave(source, created);
      setOpen(false);
      reset();
    },
  });
  const error = errors.url?.message ?? save.error?.message;
  return (
    <Dialog.Root
      open={open}
      onOpenChange={(next) => {
        if (save.isPending) return;
        reset();
        save.reset();
        setOpen(next);
      }}
    >
      <Dialog.Trigger disabled={disabled} className="primary">
        <Plus size={18} />
        Tambah URL
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="overlay" />
        <Dialog.Content className="dialog">
          <Link2 className="text-accent" size={26} />
          <Dialog.Title>Tambah URL</Dialog.Title>
          <Dialog.Description>
            Simpan alamat halaman pengadaan tanpa menyertakan kata sandi atau
            token.
          </Dialog.Description>
          <form
            noValidate
            onSubmit={handleSubmit(({ url }) => save.mutate(url))}
          >
            <label htmlFor="url">URL portal</label>
            <input
              {...register("url", { onChange: () => save.reset() })}
              disabled={save.isPending}
              id="url"
              type="url"
              autoComplete="off"
              placeholder="https://contoh.co.id/pengadaan"
              aria-invalid={!!error}
              aria-describedby={error ? "input-error" : undefined}
            />
            {error && (
              <p role="alert" id="input-error">
                {error}
              </p>
            )}
            <div className="actions">
              <Dialog.Close
                type="button"
                disabled={save.isPending}
                className="secondary"
              >
                Batal
              </Dialog.Close>
              <button
                type="submit"
                className="primary"
                disabled={save.isPending}
              >
                {save.isPending ? "Menyimpan…" : "Simpan sumber"}
              </button>
            </div>
          </form>
          <Dialog.Close
            aria-label="Tutup"
            disabled={save.isPending}
            className="icon close"
          >
            <X />
          </Dialog.Close>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
