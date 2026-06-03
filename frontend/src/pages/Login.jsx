import { useState } from "react";
import { motion } from "framer-motion";
import { Button } from "../components/ui/button.jsx";
import { Card, CardContent } from "../components/ui/card.jsx";
import { loginUser, registerUser } from "../services/api";
import { useToast } from "../components/ToastProvider.jsx";
import { useNavigate } from "react-router-dom";

const Login = () => {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const { notify } = useToast();
  const navigate = useNavigate();

  const handleLogin = async () => {
    setLoading(true);
    try {
      const data = await loginUser({ username, password });
      const resolvedUsername = data.username || username;
      localStorage.setItem("user", JSON.stringify({ username: resolvedUsername }));
      notify("Login successful");
      navigate("/");
    } catch (error) {
      notify("Invalid credentials");
    } finally {
      setLoading(false);
    }
  };

  const handleRegister = async () => {
    setLoading(true);
    try {
      const data = await registerUser({ username, password });
      notify(data.message || "Registration complete. Please login.");
    } catch (error) {
      notify("Registration failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="flex min-h-[70vh] items-center justify-center"
    >
      <Card className="w-full max-w-md">
        <CardContent className="space-y-5">
          <div>
            <h2 className="font-display text-3xl font-semibold">
              <span className="bg-gradient-to-r from-aurora-400 to-ember-500 bg-clip-text text-transparent">
                Yana Shri
              </span>
            </h2>
            <p className="text-sm text-white/60">
              Your Carnatic Violin Companion 🎻
            </p>
          </div>
          <input
            value={username}
            onChange={(event) => setUsername(event.target.value)}
            placeholder="Username"
            className="w-full rounded-2xl border border-white/10 bg-white/5 px-4 py-3 text-sm text-white"
          />
          <input
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            placeholder="Password"
            className="w-full rounded-2xl border border-white/10 bg-white/5 px-4 py-3 text-sm text-white"
          />
          <div className="flex gap-3">
            <Button onClick={handleLogin} disabled={loading} className="flex-1">
              {loading ? "Please wait" : "Login"}
            </Button>
            <Button
              variant="secondary"
              onClick={handleRegister}
              disabled={loading}
              className="flex-1"
            >
              Register
            </Button>
          </div>
        </CardContent>
      </Card>
    </motion.div>
  );
};

export default Login;
