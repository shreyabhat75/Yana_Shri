import { useEffect, useRef } from "react";
import { createPortal } from "react-dom";

export default function Modal({ label, drawer = false, onDismiss, children }) {
  const ref = useRef(null);

  useEffect(() => {
    const dialog = ref.current;
    const root = document.documentElement;
    const overflow = root.style.overflow;
    root.style.overflow = "hidden";
    dialog.showModal();
    return () => {
      dialog.close();
      root.style.overflow = overflow;
    };
  }, []);

  return createPortal(
    <dialog
      ref={ref}
      aria-label={label}
      className={drawer ? "app-dialog nav-drawer" : "app-dialog"}
      onCancel={(event) => {
        event.preventDefault();
        onDismiss();
      }}
      onClick={(event) => {
        if (event.target === ref.current) onDismiss();
      }}
    >
      {children}
    </dialog>,
    document.body
  );
}
