import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ToastProvider } from './context/ToastContext';
import { ProtectedRoute } from './components/layout/ProtectedRoute';

import Login from './pages/Login';
import Register from './pages/Register';
import Dashboard from './pages/Dashboard';
import Chat from './pages/Chat';
import Assessments from './pages/Assessments';
import AssessmentSession from './pages/AssessmentSession';
import Exercises from './pages/Exercises';
import ExerciseSession from './pages/ExerciseSession';
import Progress from './pages/Progress';
import Profile from './pages/Profile';
import MyTherapist from './pages/MyTherapist';
import Appointments from './pages/Appointments';
import TherapistDashboard from './pages/TherapistDashboard';
import TherapistPatients from './pages/TherapistPatients';
import TherapistMessages from './pages/TherapistMessages';
import TherapistProfile from './pages/TherapistProfile';
import TherapistAppointments from './pages/TherapistAppointments';

function RoleHomeRedirect() {
  const { user } = useAuth();
  if (!user) return <Navigate to="/login" replace />;
  return (
    <Navigate
      to={user.role === 'therapist' ? '/therapist/dashboard' : '/dashboard'}
      replace
    />
  );
}

export default function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />

            {/* Standard User Routes */}
            <Route element={<ProtectedRoute allowedRoles={['user']} />}>
              <Route path="/dashboard" element={<Dashboard />} />
              <Route path="/chat" element={<Chat />} />
              <Route path="/assessments" element={<Assessments />} />
              <Route path="/assessments/:id" element={<AssessmentSession />} />
              <Route path="/exercises" element={<Exercises />} />
              <Route path="/exercises/:exerciseId" element={<ExerciseSession />} />
              <Route path="/progress" element={<Progress />} />
              <Route path="/my-therapist" element={<MyTherapist />} />
              <Route path="/appointments" element={<Appointments />} />
              <Route path="/profile" element={<Profile />} />
            </Route>

            {/* Therapist Portal Routes */}
            <Route element={<ProtectedRoute allowedRoles={['therapist']} />}>
              <Route path="/therapist/dashboard" element={<TherapistDashboard />} />
              <Route path="/therapist/appointments" element={<TherapistAppointments />} />
              <Route path="/therapist/patients" element={<TherapistPatients />} />
              <Route path="/therapist/messages" element={<TherapistMessages />} />
              <Route path="/therapist/profile" element={<TherapistProfile />} />
            </Route>

            <Route path="/" element={<RoleHomeRedirect />} />
            <Route path="*" element={<RoleHomeRedirect />} />
          </Routes>
        </BrowserRouter>
      </ToastProvider>
    </AuthProvider>
  );
}
