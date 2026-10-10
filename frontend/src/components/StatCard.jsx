import { Card, CardContent } from "./ui/card.jsx";

const StatCard = ({ label, value, detail }) => {
  return (
    <Card>
      <CardContent>
        <p className="text-sm text-secondary">{label}</p>
        <h3 className="mt-3 text-3xl font-semibold truncate" title={value}>
          {value}
        </h3>
        <p className="mt-2 text-xs text-muted">{detail}</p>
      </CardContent>
    </Card>
  );
};

export default StatCard;
