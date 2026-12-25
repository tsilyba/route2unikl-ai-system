const DEFAULT_STEPS = [
  'Interest',
  'Upload Results',
  'AI Assessment',
  'Recommendation',
  'Preparation Plan'
];

// Workflow progress. Below the md breakpoint a compact "Step X of N" line, the current step title and a progress bar
// replace the five squares (which do not fit narrow screens); from md upwards the full stepper is shown.
const Stepper = ({ currentStep = 1, steps = DEFAULT_STEPS }) => {
  const total = steps.length;
  const current = Math.min(Math.max(currentStep, 1), total);
  return (
    <>
      <div className="md:hidden mb-6 border-b-2 border-slate-900 pb-4" data-testid="stepper-compact">
        <div className="flex items-baseline justify-between gap-3">
          <p className="font-pixel-tag text-[11px] font-bold text-blue-800 uppercase tracking-wide shrink-0">
            Step {current} of {total}
          </p>
          <p className="text-sm font-black text-slate-950 text-right break-words min-w-0">{steps[current - 1]}</p>
        </div>
        <div
          className="mt-2.5 h-2.5 w-full bg-[#fcfaf5] border-2 border-slate-900 overflow-hidden"
          role="progressbar"
          aria-label="Progress through the Route2UniKL steps"
          aria-valuemin={1}
          aria-valuemax={total}
          aria-valuenow={current}
          aria-valuetext={`Step ${current} of ${total}: ${steps[current - 1]}`}
        >
          <div className="h-full bg-[#1e3a8a] transition-all" style={{ width: `${(current / total) * 100}%` }} />
        </div>
      </div>

      <div className="hidden md:flex justify-between items-center mb-10 border-b-2 border-slate-200 pb-7" data-testid="stepper-full">
        {steps.map((step, idx) => {
          const stepNum = idx + 1;
          const isCompleted = stepNum < currentStep;
          const isCurrent = stepNum === currentStep;

          return (
            <div key={idx} className="flex flex-col items-center flex-1 relative" aria-current={isCurrent ? 'step' : undefined}>
              {/* Step Square */}
              <div
                className={`w-10 h-10 border-2 border-slate-900 flex items-center justify-center font-black text-sm mb-2 z-10 transition-all ${
                  isCompleted
                    ? 'bg-emerald-600 text-white shadow-[2px_2px_0_#0f172a]'
                    : isCurrent
                    ? 'bg-[#f5b935] text-slate-950 shadow-[3px_3px_0_#0f172a]'
                    : 'bg-[#fcfaf5] text-slate-400 border-slate-300'
                }`}
              >
                {isCompleted ? '✓' : stepNum}
              </div>

              {/* Step Label */}
              <span
                className={`text-xs font-extrabold text-center px-1 ${
                  isCurrent ? 'text-slate-950' : isCompleted ? 'text-emerald-700' : 'text-slate-400'
                }`}
              >
                {step}
              </span>

              {/* Connecting Line to next step */}
              {idx < steps.length - 1 && (
                <div
                  className={`absolute top-5 left-1/2 w-full h-[2px] -z-0 transition-all ${
                    stepNum < currentStep ? 'bg-slate-900' : 'bg-slate-200'
                  }`}
                />
              )}
            </div>
          );
        })}
      </div>
    </>
  );
};

export default Stepper;
