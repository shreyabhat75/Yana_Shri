import { Card, CardContent } from "./ui/card.jsx";

const StatCard = ({ label, value, detail }) => {
  return (
    <Card>
      <CardContent className="grid grid-cols-[1fr_auto] items-center gap-x-3 sm:block">
        <p className="text-sm text-secondary">{label}</p>
        <h3 className="row-span-2 max-w-40 text-right text-xl sm:max-w-none sm:text-left font-semibold sm:mt-3 sm:text-3xl" title={value}>
          {value}
        </h3>
        <p className="sm:mt-2 text-xs text-muted">{detail}</p>
      </CardContent>
    </Card>
  );
};

export default StatCard;
