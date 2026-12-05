import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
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
import RelaxationSleep from './pages/RelaxationSleep';
import ExploreVideos from './pages/ExploreVideos';
import TherapyReport from './pages/TherapyReport';
import MyTherapist from './pages/MyTherapist';
import TherapistDashboard from './pages/TherapistDashboard';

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
              <Route path="/relaxation" element={<RelaxationSleep />} />
              <Route path="/videos" element={<ExploreVideos />} />
              <Route path="/progress" element={<Progress />} />
              <Route path="/therapist" element={<MyTherapist />} />
              <Route path="/reports" element={<TherapyReport />} />
              <Route path="/profile" element={<Profile />} />
            </Route>

            {/* Dedicated Therapist Dashboard Routes */}
            <Route element={<ProtectedRoute allowedRoles={['therapist']} />}>
              <Route path="/therapist-dashboard" element={<TherapistDashboard section="overview" />} />
              <Route path="/therapist-dashboard/patients" element={<TherapistDashboard section="patients" />} />
              <Route path="/therapist-dashboard/messages" element={<TherapistDashboard section="messages" />} />
              <Route path="/therapist-dashboard/reports" element={<TherapistDashboard section="reports" />} />
              <Route path="/therapist-dashboard/appointments" element={<TherapistDashboard section="appointments" />} />
              <Route path="/therapist-dashboard/profile" element={<TherapistDashboard section="profile" />} />
            </Route>

            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Routes>
        </BrowserRouter>
      </ToastProvider>
    </AuthProvider>
  );
}
