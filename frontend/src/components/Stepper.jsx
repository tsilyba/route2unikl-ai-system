const DEFAULT_STEPS = [
  'Interest',
  'Upload Results',
  'AI Assessment',
  'Recommendation',
  'Preparation Plan'
];

// Workflow progress. Below the md breakpoint a compact "Step X of N" line, the current step title and a progress bar
// replace the five circles (which do not fit narrow screens); from md upwards the original stepper is unchanged.
const Stepper = ({ currentStep = 1, steps = DEFAULT_STEPS }) => {
  const total = steps.length;
  const current = Math.min(Math.max(currentStep, 1), total);
  return (
    <>
      <div className="md:hidden mb-6 border-b border-gray-100 pb-4" data-testid="stepper-compact">
        <div className="flex items-baseline justify-between gap-3">
          <p className="text-xs font-bold text-blue-600 uppercase tracking-wider shrink-0">Step {current} of {total}</p>
          <p className="text-sm font-bold text-gray-800 text-right break-words min-w-0">{steps[current - 1]}</p>
        </div>
        <div
          className="mt-2 h-2 w-full rounded-full bg-gray-100 overflow-hidden"
          role="progressbar"
          aria-label="Progress through the Route2UniKL steps"
          aria-valuemin={1}
          aria-valuemax={total}
          aria-valuenow={current}
          aria-valuetext={`Step ${current} of ${total}: ${steps[current - 1]}`}
        >
          <div className="h-full rounded-full bg-blue-600 transition-all" style={{ width: `${(current / total) * 100}%` }} />
        </div>
      </div>

      <div className="hidden md:flex justify-between items-center mb-12 border-b pb-8" data-testid="stepper-full">
        {steps.map((step, idx) => {
          const stepNum = idx + 1;
          const isCompleted = stepNum < currentStep;
          const isCurrent = stepNum === currentStep;

          return (
            <div key={idx} className="flex flex-col items-center flex-1 relative" aria-current={isCurrent ? 'step' : undefined}>
              {/* Step Circle */}
              <div
                className={`w-10 h-10 rounded-full flex items-center justify-center font-bold mb-2 z-10 transition-all ${
                  isCompleted
                    ? 'bg-blue-600 text-white shadow-md'
                    : isCurrent
                    ? 'bg-blue-600 text-white shadow-md ring-4 ring-blue-100'
                    : 'bg-gray-100 text-gray-400'
                }`}
              >
                {isCompleted ? '✓' : stepNum}
              </div>

              {/* Step Label */}
              <span
                className={`text-xs font-bold text-center px-1 ${
                  isCurrent || isCompleted ? 'text-blue-600' : 'text-gray-400'
                }`}
              >
                {step}
              </span>

              {/* Connecting Line to next step */}
              {idx < steps.length - 1 && (
                <div
                  className={`absolute top-5 left-1/2 w-full h-[2px] -z-0 transition-all ${
                    stepNum < currentStep ? 'bg-blue-600' : 'bg-gray-200'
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
