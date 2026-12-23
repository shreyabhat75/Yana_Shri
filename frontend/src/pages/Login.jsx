import { useState } from "react";
import { motion } from "framer-motion";
import { Button } from "../components/ui/button.jsx";
import { Card, CardContent } from "../components/ui/card.jsx";
import { useAuth } from "../contexts/AuthContext";
import { useToast } from "../components/ToastProvider.jsx";
import { useNavigate } from "react-router-dom";
import { GoogleOAuthProvider, GoogleLogin } from "@react-oauth/google";

const GOOGLE_CLIENT_ID =
  import.meta.env.VITE_GOOGLE_CLIENT_ID ||
  "965720846743-h74389741n1m0v57hi3m29gn2h0mi6b1.apps.googleusercontent.com";

const Login = () => {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [isRegister, setIsRegister] = useState(false);
  const [loading, setLoading] = useState(false);
  const { login, register, googleLogin } = useAuth();
  const { notify } = useToast();
  const navigate = useNavigate();

  const handleEmailAuth = async () => {
    if (!email || !password) {
      notify("Email/username and password required");
      return;
    }
    setLoading(true);
    try {
      if (isRegister) {
        if (!name) {
          notify("Name is required for registration");
          setLoading(false);
          return;
        }
        await register({ email, password, name });
        notify("Registered successfully!");
      } else {
        await login({ login: email, password });
        notify("Login successful");
      }
      navigate("/");
    } catch (error) {
      const msg = error?.response?.data?.error || (isRegister ? "Registration failed" : "Invalid credentials");
      notify(msg);
    } finally {
      setLoading(false);
    }
  };

  const handleGoogleSuccess = async (credentialResponse) => {
    setLoading(true);
    try {
      await googleLogin(credentialResponse.credential);
      notify("Google sign-in successful");
      navigate("/");
    } catch (error) {
      const msg = error?.response?.data?.error || "Google sign-in failed";
      notify(msg);
    } finally {
      setLoading(false);
    }
  };

  const handleGoogleError = () => {
    notify("Google sign-in failed");
  };

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="flex min-h-[70dvh] items-center justify-center"
    >
      <Card className="w-full max-w-md">
        <CardContent>
          <form className="space-y-4 sm:space-y-5" onSubmit={(event) => {
            event.preventDefault();
            if (!loading) handleEmailAuth();
          }}>
            <div>
              <h2 className="font-display text-3xl font-semibold text-primary">
                <span className="bg-gradient-to-r from-aurora-400 to-ember-500 bg-clip-text text-transparent">
                  Yana Shri
                </span>
              </h2>
              <p className="text-sm text-secondary">
                Your Carnatic Violin Companion
              </p>
            </div>

            {isRegister && (
              <input
                value={name}
                onChange={(event) => setName(event.target.value)}
                placeholder="Full Name"
                aria-label="Full name"
                autoComplete="name"
                className="w-full rounded-2xl border border-subtle bg-input px-4 py-3 text-sm text-primary placeholder:text-muted"
              />
            )}
            <input
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder={isRegister ? "Email" : "Email or Username"}
              aria-label={isRegister ? "Email" : "Email or username"}
              autoCapitalize="none"
              autoCorrect="off"
              spellCheck={false}
              autoComplete={isRegister ? "email" : "username"}
              inputMode={isRegister ? "email" : "text"}
              className="w-full rounded-2xl border border-subtle bg-input px-4 py-3 text-sm text-primary placeholder:text-muted"
            />
            <input
              type="password"
              aria-label="Password"
              autoComplete={isRegister ? "new-password" : "current-password"}
              enterKeyHint="go"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="Password"
              className="w-full rounded-2xl border border-subtle bg-input px-4 py-3 text-sm text-primary placeholder:text-muted"
            />
            <div className="flex gap-3">
              <Button type="submit" disabled={loading} className="flex-1">
                {loading ? "Please wait" : isRegister ? "Register" : "Login"}
              </Button>
              <Button
                type="button"
                variant="secondary"
                onClick={() => setIsRegister(!isRegister)}
                disabled={loading}
                className="flex-1"
              >
                {isRegister ? "Back to Login" : "Register"}
              </Button>
            </div>

          </form>
          {GOOGLE_CLIENT_ID && (
            <>
              <div className="relative my-5">
                <div className="absolute inset-0 flex items-center">
                  <div className="w-full border-t border-subtle" />
                </div>
                <div className="relative flex justify-center text-xs">
                  <span className="bg-card px-2 text-muted">
                    Or continue with
                  </span>
                </div>
              </div>
              <div className="flex justify-center">
                <GoogleOAuthProvider clientId={GOOGLE_CLIENT_ID}>
                  <GoogleLogin
                    onSuccess={handleGoogleSuccess}
                    onError={handleGoogleError}
                    theme="outline"
                    size="large"
                    shape="pill"
                    text="signin_with"
                  />
                </GoogleOAuthProvider>
              </div>
            </>
          )}
        </CardContent>
      </Card>
    </motion.div>
  );
};

export default Login;