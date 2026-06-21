import { Outlet } from "react-router-dom";
import Navbar from "./Navbar";
import ToastNotificaciones from "./ToastNotificaciones";
import PedidosWSGlobal from "./PedidosWSGlobal";

export default function Layout() {
  return (
    <div className="min-h-screen flex flex-col bg-[#f2f2f7] dark:bg-black">
      <Navbar />
      <main className="flex-1">
        <Outlet />
      </main>
      <PedidosWSGlobal />
      <ToastNotificaciones />
    </div>
  );
}
