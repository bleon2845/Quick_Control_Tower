export type Locale = "es" | "en";

export type TranslationKey = keyof typeof translations.es;

export const translations = {
  es: {
    meta: {
      title: "Quick Control Tower | Centro de Análisis de Datos Empresarial",
      description:
        "Plataforma empresarial de Quick para centralizar, analizar y visualizar datos desde Mintsoft, Primus, QuickBooks, Bigin CRM y más sistemas en un solo lugar.",
    },
    nav: {
      home: "Inicio",
      platform: "Plataforma",
      integrations: "Integraciones",
      benefits: "Beneficios",
      contact: "Contacto",
      login: "Iniciar Sesión",
      menu: "Menú",
      dashboard: "Panel",
      logout: "Cerrar Sesión",
    },
    hero: {
      badge: "Plataforma Empresarial de Inteligencia de Datos",
      titleQuick: "Quick ",
      titleControl: "Control Tower",
      description:
        "Centralice, analice y visualice datos de múltiples sistemas en una sola plataforma. Tome decisiones estratégicas con información en tiempo real desde Mintsoft, Primus, QuickBooks, Bigin CRM y más.",
      explorePlatform: "Explorar Plataforma",
      viewIntegrations: "Ver Integraciones",
      stats: {
        multiSource: "Multi-fuente",
        dashboards: "Dashboards",
        security: "Seguridad",
        analysis: "Análisis",
        multiSourceValue: "10+",
        dashboardsValue: "Real-time",
        securityValue: "Enterprise",
        analysisValue: "Avanzado",
      },
    },
    features: {
      section: "Plataforma",
      title: "Todo lo que necesita para",
      titleHighlight: "controlar su operación",
      subtitle:
        "Una solución integral diseñada para empresas que requieren visibilidad total sobre sus operaciones logísticas, financieras y comerciales.",
      items: {
        consolidation: {
          title: "Consolidación de Datos",
          description:
            "Unifique información dispersa en múltiples sistemas en un único repositorio centralizado y confiable.",
        },
        dashboards: {
          title: "Dashboards Interactivos",
          description:
            "Visualice KPIs críticos con paneles dinámicos personalizables para cada área de su organización.",
        },
        sync: {
          title: "Sincronización Automática",
          description:
            "Mantenga sus datos actualizados con conectores que sincronizan información en tiempo real o programado.",
        },
        reports: {
          title: "Reportes Avanzados",
          description:
            "Genere informes detallados exportables en múltiples formatos para análisis profundo y auditorías.",
        },
        alerts: {
          title: "Alertas Inteligentes",
          description:
            "Configure notificaciones automáticas cuando los indicadores superen umbrales definidos por su equipo.",
        },
        access: {
          title: "Control de Acceso",
          description:
            "Gestione permisos por rol y departamento con autenticación empresarial y trazabilidad completa.",
        },
      },
    },
    integrations: {
      section: "Integraciones",
      title: "Conecte todos sus",
      titleHighlight: "sistemas",
      subtitle:
        "Quick Control Tower se integra nativamente con las plataformas que ya utiliza su empresa, eliminando silos de información.",
      bidirectional: "Sincronización bidireccional",
      items: {
        mintsoft: { name: "Mintsoft", category: "WMS / Logística", description: "Gestión de almacén y fulfillment" },
        primus: { name: "Primus", category: "TMS / Transporte", description: "Sistema de gestión de transporte" },
        quickbooks: { name: "QuickBooks", category: "Finanzas", description: "Contabilidad y facturación" },
        bigin: { name: "Bigin CRM", category: "CRM / Ventas", description: "Gestión de relaciones con clientes" },
        api: { name: "APIs Personalizadas", category: "Conectores", description: "Integración con sistemas propios" },
        more: { name: "Más sistemas", category: "Expansible", description: "Arquitectura abierta para nuevas fuentes" },
      },
    },
    benefits: {
      section: "Beneficios",
      title: "Por qué elegir",
      titleHighlight: "Quick Control Tower",
      items: {
        speed: {
          title: "Decisiones más rápidas",
          description: "Reduzca el tiempo de análisis de horas a minutos con datos consolidados y accesibles al instante.",
          metric: "85%",
          metricLabel: "menos tiempo en reportes",
        },
        scale: {
          title: "Escalabilidad empresarial",
          description: "Arquitectura diseñada para crecer con su negocio, desde operaciones locales hasta multi-región.",
          metric: "∞",
          metricLabel: "fuentes de datos",
        },
        security: {
          title: "Seguridad de nivel corporativo",
          description: "Encriptación end-to-end, auditoría de accesos y cumplimiento con estándares empresariales.",
          metric: "SOC2",
          metricLabel: "arquitectura preparada",
        },
        vision: {
          title: "Visión 360° del negocio",
          description: "Obtenga una perspectiva unificada de logística, finanzas y ventas en un solo panel de control.",
          metric: "360°",
          metricLabel: "visibilidad operativa",
        },
      },
    },
    footer: {
      description:
        "Plataforma empresarial de análisis y control de datos desarrollada por Quick para centralizar la inteligencia operativa de su organización.",
      platform: "Plataforma",
      platformLinks: ["Dashboards", "Reportes", "Integraciones", "API"],
      contact: "Contacto",
      email: "info@quick.com",
      phone: "+1 (800) QUICK-NOW",
      location: "Estados Unidos",
      rights: "Todos los derechos reservados.",
      privacy: "Privacidad",
      terms: "Términos",
      support: "Soporte",
    },
    login: {
      title: "Acceso al Sistema",
      subtitle: "Ingrese sus credenciales para acceder a Quick Control Tower",
      email: "Correo electrónico",
      emailPlaceholder: "usuario@quick.com",
      password: "Contraseña",
      remember: "Recordarme",
      forgot: "¿Olvidó su contraseña?",
      submit: "Ingresar",
      verifying: "Verificando...",
      restricted: "Acceso restringido a personal autorizado de Quick",
      close: "Cerrar",
      otpTitle: "Verificación de doble factor",
      otpSubtitle: "Ingrese el código de 6 dígitos enviado a su correo electrónico",
      otpCode: "Código de verificación",
      otpSubmit: "Verificar código",
      otpResend: "Reenviar código",
      otpChecking: "Verificando código...",
      back: "Volver",
    },
    dashboard: {
      welcome: "Bienvenido",
      profile: "Perfil",
      company: "Compañía",
      internalUser: "Usuario Quick",
      clientDashboards: "Dashboards de su compañía",
      allDashboards: "Dashboards analíticos",
      yourModules: "Módulos disponibles según su perfil",
      noAccess: "No tiene módulos asignados. Contacte al administrador.",
      modules: {
        dashboards: { title: "Dashboards", description: "Paneles de control e indicadores en tiempo real" },
        reports: { title: "Reportes", description: "Informes avanzados y exportación de datos" },
        integrations: { title: "Integraciones", description: "Gestión de conectores y fuentes de datos" },
        api: { title: "API", description: "Documentación y claves de acceso a la API" },
        users: { title: "Usuarios", description: "Administración de usuarios y perfiles" },
        settings: { title: "Configuración", description: "Ajustes generales del sistema" },
      },
    },
    language: {
      es: "Español",
      en: "English",
    },
    sidebar: {
      home: "Home",
      customerKpi: "Customer KPI",
      inbound: "Inbound",
      outbound: "Outbound",
      containers: "Containers",
      finances: "Finances",
      financesDashboard: "Dashboard",
      financesSettings: "Configuración",
      rates: "Rates EasyPost",
      inventory: "Inventory",
      commercial: "Commercial KPIs",
      comingSoon: "Próximamente",
      collapse: "Contraer menú",
      expand: "Expandir menú",
      hide: "Ocultar menú",
      show: "Mostrar menú",
    },
    kpi: {
      inbound: {
        title: "Inbound KPI Dashboard",
        subtitle: "Visibilidad por cliente de KPIs inbound, desempeño on-time y tendencias de volumen",
      },
      outbound: {
        title: "Outbound KPI Dashboard",
        subtitle: "Visibilidad por cliente de KPIs outbound, desempeño on-time y tendencias de volumen",
      },
      migrationNote:
        "Los gráficos y tablas de esta página se migran desde Streamlit. Los datos provienen de PostgreSQL (analytics Mintsoft).",
      clientScope: "Datos filtrados para el cliente",
    },
    finance: {
      title: "Análisis Financiero",
      subtitle: "Presupuesto, ingresos y cumplimiento por línea de negocio (Budget Compliance, YTD, Quotes, Customers)",
      filters: "Filtros",
      analysisMonth: "Mes de análisis",
      businessLine: "Línea de negocio",
      budgetCompliance: "Budget Compliance",
      complianceGauges: "Ejecución del mes",
      workDays: "Días hábiles",
      cutoffDays: "Días transcurridos",
      remainingDays: "Días restantes",
      pctExecution: "% ejecución del mes",
      ytdAccumulated: "Acumulado mensual (YTD)",
      charts: "Gráficos",
      chartYtd: "YTD",
      chartQuotes: "Quotes",
      quotes: "Cotizaciones",
      customers: "Clientes",
      navDashboard: "Dashboard",
      navSettings: "Configuración",
      commercialYtd: "Commercial Performance YTD",
      newCustomers: "New Customers",
      settingsTitle: "Configuración y Analysis",
      settingsSubtitle: "Carga de archivos, actualización de base de datos y ejecución del pipeline de análisis.",
      systemFiles: "Archivos del sistema",
      runAnalysis: "Ejecutar Analysis",
      summaryRules: "Reglas de resumen (condiciones)",
      pipelineTitle: "Pipeline del último Analysis",
      databaseUpdates: "Actualizaciones de base de datos",
      qbAnalyticsRebuild: "QuickBooks analytics",
    },
  },
  en: {
    meta: {
      title: "Quick Control Tower | Enterprise Data Analytics Hub",
      description:
        "Quick's enterprise platform to centralize, analyze, and visualize data from Mintsoft, Primus, QuickBooks, Bigin CRM, and more systems in one place.",
    },
    nav: {
      home: "Home",
      platform: "Platform",
      integrations: "Integrations",
      benefits: "Benefits",
      contact: "Contact",
      login: "Sign In",
      menu: "Menu",
      dashboard: "Dashboard",
      logout: "Sign Out",
    },
    hero: {
      badge: "Enterprise Data Intelligence Platform",
      titleQuick: "Quick ",
      titleControl: "Control Tower",
      description:
        "Centralize, analyze, and visualize data from multiple systems in a single platform. Make strategic decisions with real-time information from Mintsoft, Primus, QuickBooks, Bigin CRM, and more.",
      explorePlatform: "Explore Platform",
      viewIntegrations: "View Integrations",
      stats: {
        multiSource: "Multi-source",
        dashboards: "Dashboards",
        security: "Security",
        analysis: "Analysis",
        multiSourceValue: "10+",
        dashboardsValue: "Real-time",
        securityValue: "Enterprise",
        analysisValue: "Advanced",
      },
    },
    features: {
      section: "Platform",
      title: "Everything you need to",
      titleHighlight: "control your operations",
      subtitle:
        "A comprehensive solution designed for companies that require full visibility over their logistics, financial, and commercial operations.",
      items: {
        consolidation: {
          title: "Data Consolidation",
          description:
            "Unify scattered information across multiple systems into a single centralized and reliable repository.",
        },
        dashboards: {
          title: "Interactive Dashboards",
          description:
            "Visualize critical KPIs with dynamic panels customizable for each area of your organization.",
        },
        sync: {
          title: "Automatic Synchronization",
          description:
            "Keep your data up to date with connectors that sync information in real-time or on schedule.",
        },
        reports: {
          title: "Advanced Reports",
          description:
            "Generate detailed exportable reports in multiple formats for deep analysis and audits.",
        },
        alerts: {
          title: "Smart Alerts",
          description:
            "Configure automatic notifications when indicators exceed thresholds defined by your team.",
        },
        access: {
          title: "Access Control",
          description:
            "Manage permissions by role and department with enterprise authentication and full traceability.",
        },
      },
    },
    integrations: {
      section: "Integrations",
      title: "Connect all your",
      titleHighlight: "systems",
      subtitle:
        "Quick Control Tower natively integrates with the platforms your company already uses, eliminating information silos.",
      bidirectional: "Bidirectional synchronization",
      items: {
        mintsoft: { name: "Mintsoft", category: "WMS / Logistics", description: "Warehouse and fulfillment management" },
        primus: { name: "Primus", category: "TMS / Transport", description: "Transportation management system" },
        quickbooks: { name: "QuickBooks", category: "Finance", description: "Accounting and invoicing" },
        bigin: { name: "Bigin CRM", category: "CRM / Sales", description: "Customer relationship management" },
        api: { name: "Custom APIs", category: "Connectors", description: "Integration with proprietary systems" },
        more: { name: "More systems", category: "Expandable", description: "Open architecture for new data sources" },
      },
    },
    benefits: {
      section: "Benefits",
      title: "Why choose",
      titleHighlight: "Quick Control Tower",
      items: {
        speed: {
          title: "Faster decisions",
          description: "Reduce analysis time from hours to minutes with consolidated, instantly accessible data.",
          metric: "85%",
          metricLabel: "less time on reports",
        },
        scale: {
          title: "Enterprise scalability",
          description: "Architecture designed to grow with your business, from local operations to multi-region.",
          metric: "∞",
          metricLabel: "data sources",
        },
        security: {
          title: "Corporate-grade security",
          description: "End-to-end encryption, access auditing, and compliance with enterprise standards.",
          metric: "SOC2",
          metricLabel: "ready architecture",
        },
        vision: {
          title: "360° business vision",
          description: "Get a unified perspective of logistics, finance, and sales in a single control panel.",
          metric: "360°",
          metricLabel: "operational visibility",
        },
      },
    },
    footer: {
      description:
        "Enterprise data analytics and control platform developed by Quick to centralize your organization's operational intelligence.",
      platform: "Platform",
      platformLinks: ["Dashboards", "Reports", "Integrations", "API"],
      contact: "Contact",
      email: "info@quick.com",
      phone: "+1 (800) QUICK-NOW",
      location: "United States",
      rights: "All rights reserved.",
      privacy: "Privacy",
      terms: "Terms",
      support: "Support",
    },
    login: {
      title: "System Access",
      subtitle: "Enter your credentials to access Quick Control Tower",
      email: "Email address",
      emailPlaceholder: "user@quick.com",
      password: "Password",
      remember: "Remember me",
      forgot: "Forgot your password?",
      submit: "Sign In",
      verifying: "Verifying...",
      restricted: "Access restricted to authorized Quick personnel",
      close: "Close",
      otpTitle: "Two-factor verification",
      otpSubtitle: "Enter the 6-digit code sent to your email",
      otpCode: "Verification code",
      otpSubmit: "Verify code",
      otpResend: "Resend code",
      otpChecking: "Verifying code...",
      back: "Back",
    },
    dashboard: {
      welcome: "Welcome",
      profile: "Profile",
      company: "Company",
      internalUser: "Quick User",
      clientDashboards: "Your company dashboards",
      allDashboards: "Analytics dashboards",
      yourModules: "Modules available based on your profile",
      noAccess: "No modules assigned. Contact your administrator.",
      modules: {
        dashboards: { title: "Dashboards", description: "Control panels and real-time indicators" },
        reports: { title: "Reports", description: "Advanced reports and data export" },
        integrations: { title: "Integrations", description: "Connector and data source management" },
        api: { title: "API", description: "API documentation and access keys" },
        users: { title: "Users", description: "User and profile administration" },
        settings: { title: "Settings", description: "General system settings" },
      },
    },
    language: {
      es: "Español",
      en: "English",
    },
    sidebar: {
      home: "Home",
      customerKpi: "Customer KPI",
      inbound: "Inbound",
      outbound: "Outbound",
      containers: "Containers",
      finances: "Finances",
      financesDashboard: "Dashboard",
      financesSettings: "Settings",
      rates: "Rates EasyPost",
      inventory: "Inventory",
      commercial: "Commercial KPIs",
      comingSoon: "Coming soon",
      collapse: "Collapse menu",
      expand: "Expand menu",
      hide: "Hide menu",
      show: "Show menu",
    },
    kpi: {
      inbound: {
        title: "Inbound KPI Dashboard",
        subtitle: "Client-level visibility of inbound KPIs, on-time performance, and volume trends",
      },
      outbound: {
        title: "Outbound KPI Dashboard",
        subtitle: "Client-level visibility of outbound KPIs, on-time performance, and volume trends",
      },
      migrationNote:
        "Charts and tables for this page are migrating from Streamlit. Data is sourced from PostgreSQL (Mintsoft analytics).",
      clientScope: "Data filtered for client",
    },
    finance: {
      title: "Financial Analysis",
      subtitle: "Budget, revenue and compliance by business line (Budget Compliance, YTD, Quotes, Customers)",
      filters: "Filters",
      analysisMonth: "Analysis Month",
      businessLine: "Business line",
      budgetCompliance: "Budget Compliance",
      complianceGauges: "Month execution",
      workDays: "Work days",
      cutoffDays: "Cutoff days",
      remainingDays: "Remaining days",
      pctExecution: "Month % execution",
      ytdAccumulated: "Monthly Accumulated (YTD)",
      charts: "Charts",
      chartYtd: "YTD",
      chartQuotes: "Quotes",
      quotes: "Quotes",
      customers: "Customers",
      navDashboard: "Dashboard",
      navSettings: "Settings",
      commercialYtd: "Commercial Performance YTD",
      newCustomers: "New Customers",
      settingsTitle: "Settings & Analysis",
      settingsSubtitle: "File uploads, database updates, and analysis pipeline execution.",
      systemFiles: "System files",
      runAnalysis: "Run Analysis",
      summaryRules: "Summary rules (conditions)",
      pipelineTitle: "Last Analysis pipeline",
      databaseUpdates: "Database updates",
      qbAnalyticsRebuild: "QuickBooks analytics",
    },
  },
} as const;

export function getNestedValue(obj: Record<string, unknown>, path: string): string {
  const keys = path.split(".");
  let current: unknown = obj;
  for (const key of keys) {
    if (current && typeof current === "object" && key in current) {
      current = (current as Record<string, unknown>)[key];
    } else {
      return path;
    }
  }
  return typeof current === "string" ? current : path;
}
