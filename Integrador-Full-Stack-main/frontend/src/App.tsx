import { Routes, Route, Navigate } from "react-router-dom";
import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";
import CatalogoPage from "./pages/CatalogoPage";
import CheckoutPage from "./pages/CheckoutPage";
import PedidoConfirmadoPage from "./pages/PedidoConfirmadoPage";
import MisPedidosPage from "./pages/MisPedidosPage";
import MisDireccionesPage from "./pages/MisDireccionesPage";
import PagoSuccessPage from "./pages/PagoSuccessPage";
import PagoFailurePage from "./pages/PagoFailurePage";
import PagoPendingPage from "./pages/PagoPendingPage";
import ProductosAdminPage from "./pages/ProductosAdminPage";
import InsumosAdminPage from "./pages/InsumosAdminPage";
import CategoriasAdminPage from "./pages/CategoriasAdminPage";
import AdminConfigPage from "./pages/AdminConfigPage";
import DashboardAdminPage from "./pages/DashboardAdminPage";
import UsuariosAdminPage from "./pages/UsuariosAdminPage";
import PanelPedidosPage from "./pages/PanelPedidosPage";
import PrivateRoute from "./routes/PrivateRoute";
import Layout from "./components/Layout";
import { useInitializeCart } from "./hooks/useInitializeCart";

function AppRoutes() {
  useInitializeCart();

  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />

      {/* Páginas de resultado de pago — sin Navbar */}
      <Route path="/pago/success" element={<PrivateRoute roles={["CLIENT"]}><PagoSuccessPage /></PrivateRoute>} />
      <Route path="/pago/failure" element={<PrivateRoute roles={["CLIENT"]}><PagoFailurePage /></PrivateRoute>} />
      <Route path="/pago/pending" element={<PrivateRoute roles={["CLIENT"]}><PagoPendingPage /></PrivateRoute>} />

      <Route element={<Layout />}>
        {/* Público */}
        <Route path="/" element={<CatalogoPage />} />

        {/* Cliente */}
        <Route path="/checkout" element={<PrivateRoute roles={["CLIENT"]}><CheckoutPage /></PrivateRoute>} />
        <Route path="/pedido-confirmado" element={<PrivateRoute roles={["CLIENT"]}><PedidoConfirmadoPage /></PrivateRoute>} />
        <Route path="/mis-pedidos" element={<PrivateRoute roles={["CLIENT"]}><MisPedidosPage /></PrivateRoute>} />
        <Route path="/mis-direcciones" element={<PrivateRoute roles={["CLIENT"]}><MisDireccionesPage /></PrivateRoute>} />

        {/* Admin */}
        <Route path="/admin/dashboard" element={<PrivateRoute roles={["ADMIN"]}><DashboardAdminPage /></PrivateRoute>} />
        <Route path="/admin/usuarios" element={<PrivateRoute roles={["ADMIN"]}><UsuariosAdminPage /></PrivateRoute>} />
        <Route path="/admin/pedidos" element={<PrivateRoute roles={["ADMIN", "PEDIDOS"]}><PanelPedidosPage /></PrivateRoute>} />
        <Route path="/admin/productos" element={<PrivateRoute roles={["ADMIN", "STOCK"]}><ProductosAdminPage /></PrivateRoute>} />
        <Route path="/admin/insumos" element={<PrivateRoute roles={["ADMIN", "STOCK"]}><InsumosAdminPage /></PrivateRoute>} />
        <Route path="/admin/categorias" element={<PrivateRoute roles={["ADMIN"]}><CategoriasAdminPage /></PrivateRoute>} />
        <Route path="/admin/config" element={<PrivateRoute roles={["ADMIN"]}><AdminConfigPage /></PrivateRoute>} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return <AppRoutes />;
}
