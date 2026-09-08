'use client';

import { useMemo, useState, type ReactNode } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  BookOpenCheck,
  Braces,
  Check,
  ChevronRight,
  CircleCheck,
  Clock3,
  Code2,
  Database,
  GitBranch,
  GraduationCap,
  Layers3,
  Lightbulb,
  Plane,
  RotateCcw,
  ShieldCheck,
  TerminalSquare,
  Wrench,
  X,
} from 'lucide-react';

import { Button } from '@/components/ui/button';
import { Progress, ProgressLabel } from '@/components/ui/progress';
import { glossary, layers, modules } from './learning-data';

const STORAGE_KEY = 'data-flight-school-progress-v1';

const statusLabel = {
  completed: 'CONTRATO LISTO',
  active: 'EN CABECERA',
  planned: 'PLANIFICADO',
};

export function LearningGuide() {
  const [selectedModule, setSelectedModule] = useState('00');
  const [selectedLayer, setSelectedLayer] = useState('raw');
  const [completed, setCompleted] = useState<string[]>(() => {
    if (typeof window === 'undefined') return [];
    const saved = window.localStorage.getItem(STORAGE_KEY);
    if (!saved) return [];
    try {
      const parsed: unknown = JSON.parse(saved);
      return Array.isArray(parsed) &&
        parsed.every((item) => typeof item === 'string')
        ? parsed.filter((item) => modules.some((module) => module.id === item))
        : [];
    } catch {
      window.localStorage.removeItem(STORAGE_KEY);
      return [];
    }
  });
  const [quizChoice, setQuizChoice] = useState<number | null>(null);
  const [showGlossary, setShowGlossary] = useState(false);

  const activeModule =
    modules.find((item) => item.id === selectedModule) ?? modules[0];
  const activeLayer =
    layers.find((item) => item.id === selectedLayer) ?? layers[1];
  const progress = Math.round((completed.length / modules.length) * 100);
  const quizAnswered = quizChoice !== null;
  const quizCorrect = quizChoice === activeModule.checkpoint.answer;

  const moduleGroups = useMemo(
    () => [
      { label: 'Base', items: modules.slice(0, 3) },
      { label: 'Plataforma', items: modules.slice(3, 5) },
      { label: 'Analítica e IA', items: modules.slice(5) },
    ],
    [],
  );

  function selectModule(id: string) {
    setSelectedModule(id);
    setQuizChoice(null);
    document
      .getElementById('laboratorio')
      ?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  function toggleCompleted(id: string) {
    const next = completed.includes(id)
      ? completed.filter((item) => item !== id)
      : [...completed, id];
    setCompleted(next);
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  }

  return (
    <main className="min-h-screen bg-background text-foreground">
      <header className="topbar">
        <a className="brand" href="#inicio" aria-label="Ir al inicio">
          <span className="brand-mark">
            <Plane aria-hidden="true" />
          </span>
          <span>
            <strong>DATA FLIGHT SCHOOL</strong>
            <small>fx-aeropuertos · guía viva</small>
          </span>
        </a>
        <nav aria-label="Navegación principal">
          <a href="#ruta">Ruta</a>
          <a href="#pipeline">Pipeline</a>
          <a href="#laboratorio">Laboratorio</a>
        </nav>
        <div className="status-pill">
          <span /> PRE-OP · SIN DATOS
        </div>
      </header>

      <section className="hero" id="inicio">
        <div className="eyebrow">
          <BookOpenCheck /> TU CABINA DE APRENDIZAJE
        </div>
        <h1>
          No solo construiremos
          <br />
          <em>un pipeline.</em> Aprenderás
          <br />a defender cada decisión.
        </h1>
        <p className="hero-copy">
          Sigue el viaje de un dato desde una API pública hasta una decisión de
          tesorería. Abre el código, anticipa el fallo y demuestra que entiendes
          lo que ocurre detrás de cada herramienta.
        </p>
        <div className="hero-actions">
          <Button
            className="primary-cta"
            size="lg"
            onClick={() => selectModule('00')}
          >
            Continuar por la fase 00 <ArrowRight />
          </Button>
          <a className="text-link" href="#pipeline">
            Ver el mapa completo
          </a>
        </div>
        <div className="hero-proof">
          <span>
            <CircleCheck /> 74 pruebas verdes
          </span>
          <span>
            <ShieldCheck /> extracción bloqueada
          </span>
          <span>
            <GitBranch /> guía versionada con el código
          </span>
        </div>
      </section>

      <section
        className="pipeline-panel"
        id="pipeline"
        aria-labelledby="pipeline-title"
      >
        <SectionHeading index="MAPA 01" title="El viaje del dato">
          Selecciona una capa: verás qué conserva, qué cambia y qué nunca debe
          hacer.
        </SectionHeading>
        <div className="pipeline-track">
          {layers.map((layer, index) => (
            <div className="layer-wrap" key={layer.id}>
              <button
                className={`layer-card ${layer.id} ${selectedLayer === layer.id ? 'selected' : ''}`}
                type="button"
                onClick={() => setSelectedLayer(layer.id)}
                aria-pressed={selectedLayer === layer.id}
              >
                <span className="layer-number">0{index + 1}</span>
                <Database aria-hidden="true" />
                <strong>{layer.name}</strong>
                <small>{layer.detail}</small>
              </button>
              {index < layers.length - 1 && (
                <ArrowRight className="flow-arrow" aria-hidden="true" />
              )}
            </div>
          ))}
        </div>
        <div className="layer-detail" aria-live="polite">
          <div>
            <span>CONSERVA</span>
            <p>{activeLayer.preserves}</p>
          </div>
          <div>
            <span>TRANSFORMA</span>
            <p>{activeLayer.changes}</p>
          </div>
          <div className="danger">
            <span>NUNCA</span>
            <p>{activeLayer.forbidden}</p>
          </div>
          <code>{activeLayer.example}</code>
        </div>
        <div className="lesson-callout">
          <Braces aria-hidden="true" />
          <div>
            <strong>Modelo mental</strong>
            <p>
              Raw no es “dato sucio”: es evidencia. Bronze cambia la forma,
              Silver normaliza el significado y Gold responde preguntas de
              negocio.
            </p>
          </div>
          <span>CONCEPTO · LINAJE</span>
        </div>
      </section>

      <section className="route-section" id="ruta">
        <SectionHeading
          index="PLAN DE VUELO"
          title="Aprende al ritmo del proyecto"
        >
          La guía distingue el estado del software de tu comprensión. Marcar una
          lección no completa una fase técnica.
        </SectionHeading>
        <div className="learning-layout">
          <aside className="module-nav" aria-label="Módulos de aprendizaje">
            <Progress value={progress} className="learning-progress">
              <ProgressLabel>Tu comprensión</ProgressLabel>
              <span className="progress-number">{progress}%</span>
            </Progress>
            {moduleGroups.map((group) => (
              <div className="module-group" key={group.label}>
                <span>{group.label}</span>
                {group.items.map((module) => (
                  <button
                    key={module.id}
                    type="button"
                    className={selectedModule === module.id ? 'active' : ''}
                    onClick={() => selectModule(module.id)}
                  >
                    <b>{module.id}</b>
                    <span>
                      <strong>{module.title}</strong>
                      <small>{statusLabel[module.status]}</small>
                    </span>
                    <ChevronRight />
                  </button>
                ))}
              </div>
            ))}
            <button
              className="glossary-button"
              type="button"
              onClick={() => setShowGlossary(!showGlossary)}
            >
              <Layers3 />{' '}
              {showGlossary ? 'Ocultar glosario' : 'Abrir glosario esencial'}
            </button>
          </aside>

          <article className="module-content" id="laboratorio">
            {showGlossary ? (
              <Glossary onClose={() => setShowGlossary(false)} />
            ) : (
              <>
                <div className="module-head">
                  <div>
                    <span className="section-index">
                      {activeModule.eyebrow}
                    </span>
                    <h2>{activeModule.title}</h2>
                    <p>{activeModule.summary}</p>
                  </div>
                  <div className="module-meta">
                    <span>
                      <Clock3 /> {activeModule.duration}
                    </span>
                    <span className={`module-status ${activeModule.status}`}>
                      {statusLabel[activeModule.status]}
                    </span>
                  </div>
                </div>

                <div className="objective">
                  <GraduationCap />
                  <div>
                    <strong>Al terminar debes poder…</strong>
                    <p>{activeModule.objective}</p>
                  </div>
                </div>

                <ContentBlock
                  icon={<Lightbulb />}
                  eyebrow="01 · MODELO MENTAL"
                  title="Conceptos que sostienen esta fase"
                >
                  <div className="concept-grid">
                    {activeModule.concepts.map((item) => (
                      <div key={item.term}>
                        <strong>{item.term}</strong>
                        <p>{item.explanation}</p>
                      </div>
                    ))}
                  </div>
                </ContentBlock>

                <ContentBlock
                  icon={<GitBranch />}
                  eyebrow="02 · FLUJO"
                  title="Qué ocurre, en qué orden y cómo se demuestra"
                >
                  <ol className="step-list">
                    {activeModule.steps.map((step, index) => (
                      <li key={step.title}>
                        <span>{String(index + 1).padStart(2, '0')}</span>
                        <div>
                          <strong>{step.title}</strong>
                          <p>{step.detail}</p>
                          <code>{step.evidence}</code>
                        </div>
                      </li>
                    ))}
                  </ol>
                </ContentBlock>

                <ContentBlock
                  icon={<Wrench />}
                  eyebrow="03 · HERRAMIENTAS"
                  title="Por qué esta herramienta y no otra"
                >
                  <div className="tool-table">
                    <div className="tool-row header">
                      <span>Herramienta</span>
                      <span>Trabajo</span>
                      <span>Decisión</span>
                    </div>
                    {activeModule.tools.map((tool) => (
                      <div className="tool-row" key={tool.name}>
                        <strong>{tool.name}</strong>
                        <span>{tool.job}</span>
                        <p>
                          {tool.why}
                          <small>Alternativa: {tool.alternative}</small>
                        </p>
                      </div>
                    ))}
                  </div>
                </ContentBlock>

                {activeModule.code && (
                  <ContentBlock
                    icon={<Code2 />}
                    eyebrow="04 · CÓDIGO REAL"
                    title="Lee intención, no solo sintaxis"
                  >
                    <div className="code-lab">
                      <div className="code-title">
                        <span>
                          <TerminalSquare /> {activeModule.code.path}
                        </span>
                        <small>{activeModule.code.language}</small>
                      </div>
                      {activeModule.code.lines.map((line, index) => (
                        <div
                          className="code-line"
                          key={`${line.code}-${index}`}
                        >
                          <span>{index + 1}</span>
                          <code>{line.code}</code>
                          {line.note && <p>{line.note}</p>}
                        </div>
                      ))}
                    </div>
                  </ContentBlock>
                )}

                <ContentBlock
                  icon={<AlertTriangle />}
                  eyebrow="05 · FALLOS SILENCIOSOS"
                  title="Lo que puede parecer correcto sin serlo"
                >
                  <div className="pitfall-grid">
                    {activeModule.pitfalls.map((pitfall) => (
                      <article key={pitfall.symptom}>
                        <span>SÍNTOMA</span>
                        <h4>{pitfall.symptom}</h4>
                        <dl>
                          <dt>Causa oculta</dt>
                          <dd>{pitfall.hiddenCause}</dd>
                          <dt>Defensa</dt>
                          <dd>{pitfall.defense}</dd>
                        </dl>
                      </article>
                    ))}
                  </div>
                </ContentBlock>

                <ContentBlock
                  icon={<GraduationCap />}
                  eyebrow="06 · CHECKPOINT"
                  title="Comprueba que no solo lo has leído"
                >
                  <div className="quiz">
                    <p>{activeModule.checkpoint.question}</p>
                    <div>
                      {activeModule.checkpoint.options.map((option, index) => (
                        <button
                          type="button"
                          key={option}
                          className={
                            quizAnswered &&
                            index === activeModule.checkpoint.answer
                              ? 'correct'
                              : quizAnswered && index === quizChoice
                                ? 'wrong'
                                : ''
                          }
                          onClick={() => setQuizChoice(index)}
                          disabled={quizAnswered}
                        >
                          <span>{String.fromCharCode(65 + index)}</span>
                          {option}
                          {quizAnswered &&
                            index === activeModule.checkpoint.answer && (
                              <Check />
                            )}
                          {quizAnswered &&
                            index === quizChoice &&
                            !quizCorrect && <X />}
                        </button>
                      ))}
                    </div>
                    {quizAnswered && (
                      <aside
                        className={
                          quizCorrect ? 'feedback correct' : 'feedback wrong'
                        }
                      >
                        <strong>
                          {quizCorrect ? 'Correcto.' : 'No exactamente.'}
                        </strong>{' '}
                        {activeModule.checkpoint.explanation}
                        <button
                          type="button"
                          onClick={() => setQuizChoice(null)}
                        >
                          <RotateCcw /> Reintentar
                        </button>
                      </aside>
                    )}
                  </div>
                </ContentBlock>

                <div className="completion-box">
                  <div>
                    <strong>Progreso personal</strong>
                    <p>
                      Márcalo solo si puedes explicarlo sin leer. Se guarda
                      únicamente en este navegador.
                    </p>
                  </div>
                  <Button
                    variant={
                      completed.includes(activeModule.id)
                        ? 'secondary'
                        : 'default'
                    }
                    onClick={() => toggleCompleted(activeModule.id)}
                  >
                    {completed.includes(activeModule.id) ? (
                      <>
                        <Check /> Comprendido
                      </>
                    ) : (
                      <>
                        Marcar como comprendido <ArrowRight />
                      </>
                    )}
                  </Button>
                </div>
              </>
            )}
          </article>
        </div>
      </section>

      <section className="principles-section">
        <SectionHeading
          index="REGLA DE TRABAJO"
          title="La guía avanza con el código"
        >
          Cada agente debe enseñar la decisión, el fallo y la evidencia en el
          mismo cambio que implementa.
        </SectionHeading>
        <div className="principles-grid">
          <Principle
            number="01"
            title="Antes"
            text="Explica problema, grano, alternativa y riesgo silencioso."
          />
          <Principle
            number="02"
            title="Durante"
            text="Anota el código real y por qué existe cada invariante."
          />
          <Principle
            number="03"
            title="Después"
            text="Añade evidencia, checkpoint y una historia de fallo a la guía."
          />
        </div>
      </section>
      <footer>
        <span>DATA FLIGHT SCHOOL · guía local y versionada</span>
        <span>Sin datos reales todavía · 08 SEP 2026</span>
      </footer>
    </main>
  );
}

function SectionHeading({
  index,
  title,
  children,
}: {
  index: string;
  title: string;
  children: ReactNode;
}) {
  return (
    <div className="section-heading">
      <div>
        <span className="section-index">{index}</span>
        <h2>{title}</h2>
      </div>
      <p>{children}</p>
    </div>
  );
}

function ContentBlock({
  icon,
  eyebrow,
  title,
  children,
}: {
  icon: ReactNode;
  eyebrow: string;
  title: string;
  children: ReactNode;
}) {
  return (
    <section className="content-block">
      <div className="content-title">
        <span>{icon}</span>
        <div>
          <small>{eyebrow}</small>
          <h3>{title}</h3>
        </div>
      </div>
      {children}
    </section>
  );
}

function Principle({
  number,
  title,
  text,
}: {
  number: string;
  title: string;
  text: string;
}) {
  return (
    <article>
      <span>{number}</span>
      <h3>{title}</h3>
      <p>{text}</p>
    </article>
  );
}

function Glossary({ onClose }: { onClose: () => void }) {
  return (
    <section className="glossary">
      <div className="module-head">
        <div>
          <span className="section-index">REFERENCIA RÁPIDA</span>
          <h2>Glosario esencial</h2>
          <p>
            Definiciones cortas para volver al mapa mental cuando aparezca
            jerga.
          </p>
        </div>
        <Button variant="outline" onClick={onClose}>
          <X /> Cerrar
        </Button>
      </div>
      <div className="glossary-grid">
        {glossary.map(([term, definition]) => (
          <article key={term}>
            <strong>{term}</strong>
            <p>{definition}</p>
          </article>
        ))}
      </div>
    </section>
  );
}
