import { pretty } from '../../../lib/format';
import { Badge, Button, Card } from '../../ui';
import PersonaResultCard from './PersonaResultCard';
import { overallOf, VERDICT } from './verdict';

export default function TestCaseDetail({ run, test, personas, openReplay, onBack, onPrevious, onNext }) {
  const overall = VERDICT[overallOf(test.results)];
  const definition = test.definition;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <Button variant="ghost" onClick={onBack}>All test cases</Button>
        <span className="mr-auto" />
        <Button variant="ghost" onClick={onPrevious || undefined} disabled={!onPrevious}>Previous test</Button>
        <Button variant="ghost" onClick={onNext || undefined} disabled={!onNext}>Next test</Button>
      </div>

      <Card className="space-y-3">
        <div className="flex flex-wrap items-start gap-3">
          <h2 className="mr-auto text-2xl">{test.id} · {test.title}</h2>
          <span className={`rounded-md px-3 py-1 font-display text-sm font-semibold ${overall.band}`}>
            {overall.word} · {test.results.filter((r) => r.verdict === 'pass').length}/{test.results.length} passed
          </span>
        </div>
        {definition && (
          <>
            <p>{definition.objective} <Badge>{pretty(definition.type)}</Badge></p>
            {definition.steps.length > 0 && (
              <div>
                <h3 className="label">Steps involved in this test case</h3>
                <ol className="flex flex-wrap gap-2">
                  {definition.steps.map((step, i) => (
                    <li key={`${i}-${step}`} className="flex items-center gap-2 rounded-md border border-hx-line bg-hx-light px-3 py-1.5 text-sm">
                      <span className="font-display font-medium text-hx-blue">{i + 1}</span>{step}
                    </li>
                  ))}
                </ol>
              </div>
            )}
          </>
        )}
      </Card>

      <ul key={test.id} className="grid items-stretch gap-4 lg:grid-cols-3">
        {personas.map((persona, i) => (
          <PersonaResultCard key={persona.id} index={i} runId={run.id} persona={persona}
            result={test.results.find((r) => r.persona_id === persona.id)}
            onReplay={() => openReplay({ testId: test.id, personaId: persona.id })} />
        ))}
      </ul>
    </div>
  );
}
